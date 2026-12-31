import type {
  DailyStatus, EndReason, L10n, OrderOffer, PairOffer, SavedRun, ScreenActions, Screens, ShiftState, ShiftSummary, UpdateDef,
} from '../game/types';
import { getLang, tx } from '../game/lang';
import { S } from './strings';
import { el, money, pic } from './hud';
import { decimal } from './format';
import { pauseMenuExtras } from './pauseMenu';
import { selectVehicle, walletBalance } from '../game/economy';
import type { GarageTab } from '../game/garageStop';
import { readNumber } from '../storage';
import type { CityId } from '../game/cities';
import type { BuildState } from '../game/builds';
import { localDay, now } from '../game/clock';
import { career } from '../game/progression';
import { buildState, sceneUnseen } from '../game/rewards';
import { seenUpdates, weekView } from '../game/week';
import { startTip } from '../game/tip';
import { SHIFT_NAME, hoursText } from '../game/dayHours';
import { pushedOut, replacedBy } from '../game/updates';
import { PLAN_CHANGED_EMOJI, brokenPlan, planWord } from '../game/planChange';
import { LINES } from '../game/lines';
import { isSeen, markSeen } from '../game/cardSeen';
import { openCardGuide, cardIcon } from './cardGuide';
import { drawnCard } from './cardFace';
import { goalLine } from './goalView';
import './cards.css';
import { dayRoom, OVERTIME, secondsLeft } from '../game/shift';
import { createCityPicker } from './cityPicker';
import { KEY_ART } from './startScreen';
import { createWeekScreens, titleWeek, weekEnded, weekStrip } from './weekScreens';
import type { Dialog } from './dialog';
import { openMoreMenu } from './moreMenu';
import { dailyButton, dayRow } from './dailyRoute';
import { keptNote, resumeButtons } from './resumeButtons';
import { holdForRotate } from './touch';
import { VEHICLES, activeVehicle, type VehicleId } from '../game/vehicles';
import { vehiclePic } from './pics';
import { buildSceneOpen } from './buildScene';
import { buildRev, takeFinished, watchAgain, watchUnseen } from './buildWatch';
import { trackCard } from './rewardTrack';
import { yoldasPic } from './yoldasLook';
import { jobById } from '../game/missions/vehicleJobs';
import { itemEmoji } from '../game/orders';

const ICON = 'ui/icons/';
// A new screen ignores input this long, so a key mashed for the previous screen can't pick blind here.
const INPUT_GRACE_MS = 600;
const LATE_BOARD = 120; // s of the day left: the board says what the end of it means for this order
// Garage copy (the rest of the garage's text lives in ui/garage.ts).
const GS = {
  garage: { en: 'Garage', tr: 'Garaj' },
  wallet: { en: 'Wallet', tr: 'Cüzdan' },
  signing: { en: '{pay} in your wallet: first delivery + signing bonus', tr: 'Cüzdanında {pay}: ilk teslimat + işe giriş avansı' },
} satisfies Record<string, L10n>;
// Mission cards (S6)
const MS = {
  special: { en: 'Special job', tr: 'Özel görev' },
  only_title: { en: 'Your first job is settled', tr: 'İlk işin belli' },
  only_sub: { en: '{name} asked for you by name. No choosing.', tr: '{name} seni ismen istedi. Seçmek yok.' },
  big: { en: 'Big job', tr: 'Büyük iş' },
  locked: { en: 'Needs {vehicle} · {pay}', tr: '{vehicle} gerekir · {pay}' },
} satisfies Record<string, L10n>;

// Read-only peek at the records for the title screen; the shift module owns these keys.
const readRecord = (key: 'mfh.best' | 'mfh.bestDrift'): number => readNumber(key);

// Drift points with a thousands separator ("12,345" / "12.345").
const pts = (n: number) => Math.round(n).toLocaleString(getLang() === 'tr' ? 'tr-TR' : 'en-US');

function mmss(sec: number): string {
  const s = Math.max(0, Math.round(sec));
  return `${Math.floor(s / 60)}:${String(s % 60).padStart(2, '0')}`;
}

// Hooks main owns beyond ScreenActions: the share card and the Daily Route.
export type ScreenExtras = {
  share(): Promise<'shared' | 'saved' | 'cancelled'>;
  prepareShare(): void;
  dailyStatus(): DailyStatus;
  startDaily(): void; // or goes on with today's
  savedRun(slot: 'career' | 'daily'): SavedRun | null; // a shift left halfway
  resumeRun(): void;
  endKeptRun(): void;
  receiptUntil(): number; // performance.now() until which the HUD's delivery receipt is up
  openGarage(tab: GarageTab, at?: string): void; // at: the vehicle or cosmetic to show
  hush(): void; // YOLDAŞ breaks off
  pauseMap?: { mount(buttons: HTMLElement): void }; // absent without a road graph
  pickCity(id: CityId): void;
  replayIntro(): void;
};

export function createScreens(root: HTMLElement, actions: ScreenActions, extras: ScreenExtras): Screens {
  const layer = el('div', 'screens', root);

  let state: ShiftState | null = null;
  let builtKey = '';
  let summary: ShiftSummary | null = null; // of the end screen on show
  let prevPhase = '';
  let hired = false;
  let locked = false; // one action per built screen, so a double click/keypress can't pick twice
  let builtAt = 0;
  let openMore: () => Dialog;
  let newKey = ''; // pick-screen choices whose NEW badges are showing
  let newIds = new Set<string>();
  const cityPicker = createCityPicker({ button, act, pick: extras.pickCity, back: actions.quitToTitle });

  function act(f: () => void) {
    if (locked || buildSceneOpen() || performance.now() - builtAt < INPUT_GRACE_MS) return;
    locked = true;
    setTimeout(() => (locked = false), 400); // in case the action didn't change the screen
    f();
  }

  // ---------- the cutscenes of the car from the scrapyard ----------
  // They play over the screen, which is still there afterwards.
  function watch(again?: BuildState) {
    extras.hush();
    const back = () => void (builtAt = performance.now()); // the tap that skips it can be a double one
    if (again) watchAgain(root, again, back);
    else watchUnseen(root, back);
  }
  // Whoever leaves the slip without having watched the day's one gets to see it first. The key's puts them into the car only
  // on the slip it came with: days later they have chosen what to drive.
  function leaveSlip(go: () => void) {
    const won = state?.summary?.reward?.reward;
    if (!won || !sceneUnseen()) return go();
    extras.hush();
    watchUnseen(root, go, { byItself: true, ride: (vehicle) => won.kind === 'build' && won.step === 'key' && won.vehicle === vehicle });
  }
  const openGarage = (tab: GarageTab, at?: string) => void (buildSceneOpen() || extras.openGarage(tab, at));
  const fromSlip = { startShift: () => leaveSlip(actions.startShift), closeWeek: () => leaveSlip(actions.closeWeek), quitToTitle: () => leaveSlip(actions.quitToTitle) };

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
    sc.style.setProperty('--key-art', KEY_ART);
    const col = el('div', 'title-col', sc);
    const lang = getLang();
    const logoWrap = el('div', `title-logo logo-${lang}`, col);
    const logo = el('img', 'logo-img', logoWrap);
    logo.alt = 'Maps From Hell';
    logo.src = `ui/brand/logo_${lang}.png`;
    logo.onerror = () => logo.replaceWith(el('h1', 'logo-fb', undefined, lang === 'tr' ? 'Cehennem Haritası' : 'Maps From Hell'));

    const btns = el('div', 'title-btns', col);
    const run = extras.savedRun('career');
    if (run) resumeButtons(btns, button, run, { resume: extras.resumeRun, end: extras.endKeptRun, restart: actions.startShift });
    else button(btns, S.start_shift, 'Enter', actions.startShift, 'btn-primary btn-big');
    dailyButton(btns, button, extras.dailyStatus(), extras.savedRun('daily'), extras.startDaily);
    button(btns, S.free_drive, 'F', actions.freeDrive, 'btn-secondary');
    garageButton(btns);
    const more = button(btns, S.more, '', () => undefined, 'btn-secondary btn-more');
    openMore = () => openMoreMenu({ host: sc, root, opener: more, replayIntro: () => act(extras.replayIntro), toggleLang, langToggle, records, replayFinale: () => act(actions.playFinale) });
    more.onclick = openMore; // an overlay like the garage: not routed through act()
    const status = el('div', 'title-status', col);
    recordChip(status, 'coin.svg', '🪙', GS.wallet, money(walletBalance()));
    titleWeek(status, tx(career().rank.name), weekView());
    trackCard(sc, {
      garage: (at) => openGarage('vehicles', at),
      watch: () => act(watch),
      drive: (vehicle) => act(() => {
        takeFinished(buildState(vehicle));
        selectVehicle(vehicle);
        actions.freeDrive();
      }),
    });
    if (hired && state?.hiredPay) el('p', 'rank-line rank-bonus', col, tx(GS.signing, { pay: money(state.hiredPay) }));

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
      pic(yoldasPic('idle.gif'), '📍', 'mascot-img', m);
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
    b.onclick = () => openGarage('vehicles');
    return b;
  }

  // Overlay like the garage: not routed through act(), the screen underneath stays.
  function guideButton(parent: HTMLElement) {
    const b = button(parent, S.guide_btn, '', () => undefined, 'btn-secondary btn-guide');
    b.onclick = () => openCardGuide(root);
    return b;
  }

  // ---------- order board ----------
  function offerCard(parent: HTMLElement, o: OrderOffer, i: number, s: ShiftState) {
    const big = o.mission?.kind === 'big';
    const card = el('button', `ticket${big ? ' ticket-big' : ''}`, parent);
    card.type = 'button';
    card.style.setProperty('--i', String(i));
    card.onclick = () => act(() => actions.pickOffer(i));
    el('kbd', 'kbd ticket-key', card, String(i + 1));

    if (big) el('span', 'big-tab', card, tx(MS.big));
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
    if (o.twist) {
      const b = el('span', 'badge badge-twist', badges);
      pic('ui/items/warning.webp', '❗', 'badge-ico', b);
      el('span', '', b, tx(S.badge_twist));
    }
    const m = o.mission;
    if (m?.kind === 'regular') {
      const b = el('span', 'badge badge-regular', badges);
      if (o.customerPortrait) pic(`ui/customers/${o.customerPortrait}_happy.png`, '🙂', 'badge-ico badge-face', b);
      el('span', '', b, m.visit < 3 ? `${m.visit + 1}/3` : '♥');
    } else if (m?.kind === 'special') el('span', 'badge badge-special', badges, `★ ${tx(MS.special)}`);
    else if (m?.kind === 'vehicle') {
      const job = jobById(m.job);
      if (job) {
        const b = el('span', 'badge badge-job', badges);
        pic(vehiclePic(activeVehicle().id), activeVehicle().emoji, 'badge-ico badge-car', b);
        el('span', '', b, tx(job.name));
      }
    }
    if (o.package === 'passenger') {
      const b = el('span', 'badge badge-passenger', badges);
      pic(ICON + 'passenger.svg', '🧍', 'badge-ico', b);
      el('span', '', b, tx(S.badge_passenger));
    }

    const art = el('div', 'ticket-art', card);
    pic(o.item.icon, itemEmoji(o.item), 'ticket-img', art);
    el('div', 'ticket-item', card, tx(o.item.name));
    // Passenger items may already be named after the passenger ("Nuri Dede (kahveye)"): don't print the name twice.
    if (o.customer && !tx(o.item.name).startsWith(tx(o.customer))) {
      const c = el('div', 'ticket-cust', card);
      el('span', 'ticket-cust-label', c, tx(o.package === 'passenger' ? S.ticket_passenger : S.ticket_customer));
      el('span', 'ticket-cust-name', c, tx(o.customer));
    }
    if (o.note) el('div', 'ticket-note', card, big || o.crossing ? tx(o.note) : `“${tx(o.note)}”`); // the big job's is no customer's

    const route = el('div', 'ticket-route', card);
    const a = el('div', 'stop stop-pick', route);
    pic(ICON + 'pickup.svg', '🏪', 'stop-ico', a);
    el('span', 'stop-name', a, tx(o.pickup.name));
    const b = el('div', 'stop stop-drop', route);
    pic(ICON + 'destination.svg', '🏠', 'stop-ico', b);
    el('span', 'stop-name', b, tx(o.dropoff.name));

    const stats = el('div', 'ticket-stats', card);
    const st = (label: L10n, val: string, cls = '') => {
      const s = el('div', `stat ${cls}`, stats);
      el('span', 'stat-label', s, tx(label));
      el('span', 'stat-val num', s, val);
    };
    st(S.route, `${decimal(o.routeLength / 1000, 1)} km`);
    // The end of the day can come before the order's own time is up.
    const room = dayRoom(o, s.clock01);
    card.classList.toggle('wont-fit', !room.fits);
    st(room.fits ? S.eta : S.wont_fit, mmss(room.time));

    const pay = el('div', 'ticket-pay', card);
    const f = el('div', 'pay-cell', pay);
    el('span', 'stat-label', f, tx(S.fare));
    el('span', 'pay-val num', f, money(o.baseFare));
    const tip = startTip(o, s.mods);
    if (tip <= 0) return; // story jobs with a fixed fee
    const t = el('div', 'pay-cell pay-tip', pay);
    el('span', 'stat-label', t, tx(S.lbl_tip));
    const tv = el('span', 'pay-val num', t);
    pic(ICON + 'coin.svg', '', 'pay-ico', tv);
    el('span', '', tv, `+${money(tip)}`);
  }

  // Two of the cards in one tap (and key 4), under the tickets: what gets picked up, then where it goes, in order.
  function pairStrip(parent: HTMLElement, p: PairOffer) {
    const strip = el('button', 'pair', parent);
    strip.type = 'button';
    strip.onclick = () => act(actions.pickPair);
    if (p.taste) el('span', 'pair-tag', strip, tx(S.pair_taste_tag));
    el('kbd', 'kbd pair-key', strip, '4');
    const stops = el('span', 'pair-stops', strip);
    p.stops.forEach((who, i) => {
      if (i === 2) el('span', 'pair-arrow', stops, '→');
      if (i % 2 === 0) pic(ICON + (i === 0 ? 'pickup.svg' : 'destination.svg'), i === 0 ? '🏪' : '🏠', 'pair-ico', stops);
      pic(p.orders[who].item.icon, itemEmoji(p.orders[who].item), 'pair-img', stops);
    });
    const text = el('span', 'pair-text', strip);
    el('strong', '', text, tx(S.pair_take));
    el('span', 'pair-sub', text, tx(p.taste ? S.pair_taste_bonus : S.pair_bonus, { pay: money(p.bonus) }));
    const stat = (label: L10n, value: string) => {
      const c = el('span', 'pair-stat', strip);
      el('span', 'stat-label', c, tx(label));
      el('span', 'pair-val num', c, value);
    };
    stat(S.route, `${decimal(p.length / 1000, 1)} km`);
    stat(S.pair_pay, money(p.orders[0].baseFare + p.orders[1].baseFare));
  }

  function buildBoard(s: ShiftState) {
    const only = s.offers.length === 1 && s.offers[0].mission && s.offers[0].customer;
    const left = secondsLeft(s.clock01);
    const late = !only && left < LATE_BOARD;
    const sc = screen(`scr-board${only ? ' scr-only' : late ? ' scr-late' : ''}`);
    const head = el('div', 'scr-head', sc);
    pic('ui/brand/app_icon.png', '📍', 'head-ico', head);
    const ht = el('div', 'head-text', head);
    el('h2', 'scr-title', ht, tx(only ? MS.only_title : S.board_title));
    if (only || late || !goalLine(ht)) el('p', 'scr-sub', ht, only ? tx(MS.only_sub, { name: tx(only) }) : late ? tx(S.board_late, { t: mmss(left), s: OVERTIME }) : tx(S.board_sub));
    if (s.week) weekStrip(head, s.week, s.money + s.spent);
    if (s.lastOrder) el('span', 'board-tag', ht, tx(S.last_order));
    const meta = el('div', 'head-meta num', head);
    el('span', '', meta, s.clockText);
    if (!s.week) el('span', '', meta, money(s.money));
    el('span', '', meta, `★ ${decimal(s.rating, 1)}`);
    const row = el('div', 'tickets', sc);
    s.offers.slice(0, 3).forEach((o, i) => offerCard(row, o, i, s));
    if (s.pair) pairStrip(sc, s.pair);
    const lk = s.locked;
    if (lk && !s.pair) {
      // A teaser strip under the tickets, not a fourth card: not clickable, no key.
      const v = VEHICLES[lk.needs as VehicleId];
      const card = el('div', 'ticket-locked', sc);
      pic(lk.icon, '📦', 'locked-ico', card);
      el('span', 'locked-name', card, tx(lk.name));
      pic('ui/items/lock.webp', '🔒', 'locked-ico locked-lock', card);
      el('span', 'locked-need', card, tx(MS.locked, { vehicle: v ? tx(v.name) : lk.needs, pay: money(lk.pay) }));
    }
  }

  // ---------- the start of a shift: YOLDAŞ's update, then the courier's cards ----------
  function cardFace(parent: HTMLElement, u: UpdateDef) {
    el('div', 'upd-face upd-front', parent).append(drawnCard(u));
  }

  function chips(parent: HTMLElement, label: L10n, list: UpdateDef[], cls = '') {
    if (!list.length) return;
    const row = el('div', `upd-active ${cls}`, parent);
    el('span', 'upd-active-label', row, `${tx(label)}:`);
    for (const u of list) el('span', `upd-chip${u.family === 'perk' ? ' upd-chip-perk' : ''}`, row, tx(u.name));
  }

  // Her phone's notice: what she installed, what it does, what is still on it from this week, and her own word on it.
  function buildUpdate(s: ShiftState) {
    const u = s.activeUpdates[s.activeUpdates.length - 1];
    const sc = screen('scr-update');
    const news = el('div', 'news', sc);
    const flip = el('div', 'upd-flip news-card', news);
    flip.style.setProperty('--i', '0');
    cardFace(flip, u);
    const body = el('div', 'news-body', news);
    const kick = el('div', 'news-kick', body);
    pic(yoldasPic('installing.gif'), '⏳', 'news-gif', kick);
    const kt = el('div', '', kick);
    el('div', 'news-title', kt, tx(S.update_title));
    el('div', 'news-sub', kt, tx(S.update_sub));
    if (s.daily !== null) dayRow(body, s.daily);
    const today = el('div', 'news-hours', body);
    el('span', '', today, tx(SHIFT_NAME[s.hours.kind]));
    const promised = brokenPlan(s);
    if (promised) el('s', 'num', today, hoursText(promised));
    el('strong', 'num', today, hoursText(s.hours));
    el('h2', 'news-name', body, tx(u.name));
    el('p', 'news-desc', body, tx(u.desc));
    const { text, emoji } = promised ? { text: planWord(), emoji: PLAN_CHANGED_EMOJI } : LINES[u.line];
    el('p', 'news-line', body, s.mods.silent ? emoji : `“${tx(text)}”`);
    chips(body, s.daily === null ? S.update_installed : S.update_also, s.activeUpdates.slice(0, -1));
    const gone = s.week && pushedOut(s.week, s.activeUpdates, seenUpdates());
    if (gone) chips(body, S.update_removed, [gone], 'upd-gone');
    button(body, S.update_ok, 'Enter', actions.closeUpdate, 'btn-primary news-ok');
  }

  function buildCards(s: ShiftState) {
    const sc = screen(`scr-cards${s.carrying ? ' scr-carry' : ''}`);
    const head = el('div', 'scr-head', sc);
    const ht = el('div', 'head-text', head);
    el('h2', 'scr-title', ht, tx(s.carrying ? S.carry_title : S.cards_title));
    el('p', 'scr-sub', ht, tx(s.carrying ? S.carry_sub : s.daily === null ? S.cards_sub_week : S.cards_sub_day));

    if (s.carrying) {
      const grid = el('div', 'carry-grid', sc);
      s.cardChoices.forEach((u, i) => {
        const c = el('button', 'carry', grid);
        c.type = 'button';
        c.onclick = () => act(() => actions.pickCard(i));
        cardIcon(u, 'carry-ico', c);
        const text = el('div', 'carry-text', c);
        el('div', 'carry-name', text, tx(u.name));
        el('div', 'carry-desc', text, tx(u.desc));
        el('kbd', 'kbd', c, String(i + 1));
      });
      return;
    }

    const choiceKey = s.cardChoices.map((u) => u.id).join(',');
    if (choiceKey !== newKey) { // a language switch rebuilds this screen: keep the badges from the first build
      newKey = choiceKey;
      newIds = new Set(s.cardChoices.filter((u) => !isSeen(u.id)).map((u) => u.id));
      markSeen(s.cardChoices.map((u) => u.id));
    }
    const row = el('div', 'upd-cards', sc);
    s.cardChoices.forEach((u, i) => {
      const c = el('button', 'upd upd-perk', row);
      c.type = 'button';
      c.style.setProperty('--i', String(i));
      c.onclick = () => act(() => actions.pickCard(i));
      const flip = el('div', 'upd-flip', c);
      cardFace(flip, u);
      if (u.upgradeOf) el('span', 'upd-mark upd-up', flip, tx(S.card_upgrade));
      else if (newIds.has(u.id)) el('span', 'upd-mark upd-new', flip, tx(S.card_new));
      const info = el('div', 'upd-info', c);
      el('kbd', 'kbd', info, String(i + 1));
      el('div', 'upd-name', info, tx(u.name));
      el('div', 'upd-desc', info, tx(u.desc));
      const repl = replacedBy(s.cards, u);
      if (repl) el('div', 'upd-repl', info, tx(S.card_replaces, { name: tx(repl.name) }));
    });
    chips(sc, S.cards_held, s.cards);
  }

  // ---------- pause ----------
  function buildPause(s: ShiftState) {
    const sc = screen('scr-pause');
    const p = el('div', 'panel pause-panel', sc);
    const head = el('div', 'pause-head', p);
    pic(ICON + 'pause.svg', '⏸', 'panel-ico', head);
    el('h2', 'scr-title', head, tx(S.paused));
    langToggle(head);
    if (!goalLine(p)) el('p', 'scr-sub', p, tx(S.paused_sub));
    const btns = el('div', 'panel-btns pause-btns', p);
    // An upright phone can't drive (main pauses it again at once): show the rotate card instead.
    button(btns, S.resume, 'Enter', () => holdForRotate() || actions.resume(), 'btn-primary pause-wide');
    guideButton(btns);
    extras.pauseMap?.mount(btns);
    const foot = el('div', 'pause-foot', p);
    pauseMenuExtras(btns, foot); // Settings, Feedback, the privacy link
    const quit = button(btns, S.quit_title, 'Q', actions.quitToTitle, 'btn-secondary pause-wide btn-quit');
    if (s.pausedFrom === 'driving') keptNote(quit);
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
    pic('ui/items/finish.webp', '🏁', 'perk-ico', warn);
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

  // ---------- shift end, week end ----------
  const week = createWeekScreens({
    screen, button, ...fromSlip, playFinale: actions.playFinale,
    openGarage, share: doShare, prepareShare: extras.prepareShare, watch: (again) => act(() => watch(again)),
  });

  // Not routed through act(): sharing keeps the screen, and the share sheet needs this click's user activation.
  function doShare(b: HTMLElement) {
    const label = b.querySelector('.btn-label');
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
    if (s.phase === 'title') parts.push(hired ? 'hired' : '', Math.round(walletBalance()), weekView().week, buildRev(), localDay(now()));
    if (s.phase === 'board') parts.push(s.offers.map((o) => o.id).join(','));
    if (s.phase === 'update') parts.push(s.activeUpdates.map((u) => u.id).join(','));
    if (s.phase === 'cards') parts.push(s.cardChoices.map((u) => u.id).join(','), s.cards.length);
    if (s.phase === 'continue') parts.push(s.pendingEnd ?? '-');
    if (s.phase === 'finale') parts.push(s.cutscene ? 'scene' : 'card');
    if (s.phase === 'shiftEnd' || s.phase === 'week') parts.push(Math.round(walletBalance()), buildRev()); // the garage opens over both
    return parts.join('|');
  }

  // relang: the same screen rebuilt for a language switch (or after shopping in the garage over it). It keeps its input grace clock and skips the entry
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
      case 'cards':
        buildCards(s);
        break;
      case 'paused':
        buildPause(s);
        break;
      case 'continue':
        if (s.pendingEnd) buildContinue(s.pendingEnd, s.daily !== null);
        break;
      case 'shiftEnd':
        if (s.summary) week.buildEnd(s.summary, s);
        break;
      case 'week':
        if (s.summary?.week) week.buildWeek(s.summary, relang);
        break;
      case 'finale':
        if (!s.cutscene) week.buildFinale();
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
    const afterDelivery = s.phase === 'board' || s.phase === 'shiftEnd' || s.phase === 'title';
    if (afterDelivery && s.phase !== layer.dataset.phase && performance.now() < extras.receiptUntil()) return;
    const key = keyOf(s);
    // The settings lie in the layer: what a code in there changes on the screen under them waits until they are closed.
    if (key !== builtKey && !(s.phase === layer.dataset.phase && layer.querySelector('.dlg-settings'))) {
      const same = (s.phase === 'title' || s.phase === 'shiftEnd' || s.phase === 'week') && layer.dataset.phase === s.phase && summary === s.summary;
      const relang = same || (withoutLang(key) === withoutLang(builtKey) && builtKey !== '');
      summary = s.summary;
      builtKey = key;
      build(s, relang);
    }
  }

  window.addEventListener('keydown', (e) => {
    if (!state || buildSceneOpen() || e.repeat || e.ctrlKey || e.altKey || e.metaKey) return;
    // The screen for this phase isn't built yet (receipt still up, or the board waiting for offers): no blind picks.
    if (state.phase !== layer.dataset.phase && state.phase !== 'ftue' && state.phase !== 'driving' && state.phase !== 'free') return;
    const s = state;
    const k = e.key;
    const n = k >= '1' && k <= '9' ? Number(k) - 1 : -1;
    const lower = k.toLowerCase();
    let handled = true;
    switch (s.phase) {
      case 'title':
        if (k === 'Enter') act(extras.savedRun('career') ? extras.resumeRun : actions.startShift);
        else if (lower === 'f') act(actions.freeDrive);
        else if (lower === 'g') openGarage('vehicles');
        else if (lower === 'd') layer.querySelector<HTMLElement>('.btn-daily:enabled')?.click();
        else if (lower === 'l') toggleLang();
        else handled = false;
        break;
      case 'city':
        handled = cityPicker.key(k);
        break;
      case 'board':
        if (n >= 0 && n < s.offers.length) act(() => actions.pickOffer(n));
        else if (k === '4' && s.pair) act(actions.pickPair);
        else handled = false;
        break;
      case 'update':
        if (k === 'Enter') act(actions.closeUpdate);
        else handled = false;
        break;
      case 'cards':
        if (n >= 0 && n < s.cardChoices.length) act(() => actions.pickCard(n));
        else handled = false;
        break;
      case 'paused':
        if (k === 'Enter') act(actions.resume);
        else if (lower === 'q') act(actions.quitToTitle);
        else if (lower === 'l') toggleLang();
        else handled = false;
        break;
      case 'continue':
        if (k === 'Enter' && s.daily === null) act(actions.continueShift);
        else if (k === 'Escape') act(actions.declineContinue);
        else handled = false;
        break;
      case 'shiftEnd':
        if (weekEnded(s.summary) && (k === 'Enter' || k === 'Escape')) act(fromSlip.closeWeek);
        else if (k === 'Enter') act(fromSlip.startShift);
        else if (k === 'Escape') act(fromSlip.quitToTitle);
        else if (lower === 's') layer.querySelector<HTMLElement>('.btn-share')?.click();
        else if (lower === 'g' && !weekEnded(s.summary)) openGarage('vehicles');
        else handled = false;
        break;
      case 'week':
        if (s.summary?.week?.finale) {
          if (k === 'Enter' || k === 'Escape') act(actions.playFinale);
          else handled = false;
        } else if (k === 'Enter') act(actions.startShift);
        else if (k === 'Escape') act(actions.quitToTitle);
        else if (lower === 'g') openGarage('vehicles');
        else if (lower === 'r') layer.querySelector<HTMLElement>('.btn-ranks')?.click();
        else handled = false;
        break;
      case 'finale':
        // The key that skipped the scene gets here too, before its card is built.
        if (!layer.childElementCount) handled = false;
        else if (k === 'Enter') act(actions.startShift);
        else if (k === 'Escape') act(actions.quitToTitle);
        else if (lower === 's') layer.querySelector<HTMLElement>('.btn-share')?.click();
        else handled = false;
        break;
      default:
        handled = false;
    }
    if (handled) e.preventDefault();
  });

  return { render };
}
