import './ui.css';
import type {
  DeliveryResult, DoorWait, GamePhase, Hud, HudFx, HudView, L10n, MultReason, NavEvent, NavMapInfo, NavView, PackageKind, Place, RoadGraph, ShiftEvent, ShiftState, TellKind,
} from '../game/types';
import { getLang, onLangChange, tx } from '../game/lang';
import { S } from './strings';
import { playSfx } from '../sfx';
import { RADIO_NAMES, radioStation, stepRadio } from '../audio';
import { SS } from './settingsPanel';
import { createDestPointer } from './destPointer';
import { createMoodMeter } from './moodMeter';
import { createMinimap } from './minimap';
import { usingPad } from '../input';
import { tipTrustMul } from '../game/orders';
import { readJSON, writeJSON } from '../storage';
import { HORN } from './touch';
import { viewport } from './viewport';
import { decimal } from './format';

// ---------- tiny DOM helpers (shared with screens.ts) ----------

export function el<K extends keyof HTMLElementTagNameMap>(
  tag: K,
  cls: string,
  parent?: HTMLElement,
  text?: string,
): HTMLElementTagNameMap[K] {
  const e = document.createElement(tag);
  if (cls) e.className = cls;
  if (text !== undefined) e.textContent = text;
  if (parent) parent.appendChild(e);
  return e;
}

// An image that turns into an emoji/text badge if the file is missing, instead of a broken-image icon.
export function pic(src: string, fallback: string, cls: string, parent?: HTMLElement): HTMLElement {
  const img = el('img', cls, parent);
  img.alt = '';
  img.draggable = false;
  img.src = src;
  img.onerror = () => {
    const fb = el('span', `${cls} fb`, undefined, fallback);
    img.replaceWith(fb);
  };
  return img;
}

export const money = (n: number) => `₺${Math.round(n)}`;
const mmss = (sec: number) => {
  const t = Math.max(0, Math.round(sec));
  return `${Math.floor(t / 60)}:${String(t % 60).padStart(2, '0')}`;
};
const pct = (n: number) => (getLang() === 'tr' ? `%${n}` : `${n}%`); // Turkish writes the sign first
// The multiplier moves in quarter steps (×1.25), and a gain card makes thirds.
export const multLabel = (m: number) => `×${decimal(m)}`;
const stepLabel = (d: number) => `${d > 0 ? '+' : '−'}${decimal(Math.abs(d))}`;
const signedMoney = (n: number) => `${n < 0 ? '−' : '+'}${money(Math.abs(n))}`;

// ---------- HUD ----------

const ICON = 'ui/icons/';
const FACE = 'ui/yoldas/';
const TOAST_MS = 1600;
const HINT_MS = 10000;
const HINT_HIDE_KMH = 8;
const RESULT_MS = 4000; // at most: the shift's hold ends it earlier (dockResult), and the next menu (screens.ts) waits for it
const DOCK_MS = 2600; // the receipt's last line over that menu, for whoever had no time to read it on the road
const TRUST_STEP_MS = 1600; // the step on the trust chip...
const TRUST_WHY_MS = 2600; // ...with the reason beside it...
const TRUST_LOST_MS = 3600; // ...and when trust was lost
const TRUST_WHY_TIMES = 3; // each good reason is spelled out this many times, ever; then the step alone says it
const TRUST_WHY_KEY = 'mfh.trustWhy.v1';
const TELL_TOAST_MS = 4500;
const HIT_TOAST_MIN = 3; // HP; smaller hits only flash
const RATING_WARN = 3.5;
const SHAKE_MS = 300;
const WOBBLE_MS = 450;
const TIP_FLOAT_MS = 1100;
const SLAM_MS = 1500;
const RADIO_NAME_MS = 3500; // the station name stays beside the radio button this long after a change
// Toast stack above the centre stamp: at most this many (fewer on short screens); a full stack drops its least
// important toast, or the new one if everything on screen matters more.
const TOAST_MAX = 3;
const TOAST_MAX_SHORT = 1;
const SHORT_SCREEN = 500; // px
const COUNT_UP_MS = 750;
const STAR_POP_MS = 110; // between stars
const STAMP_SFX_MS = 750; // matches the receipt stamp's CSS animation delay
const COIN_TICK_MS = 90;
const LONG_NAME = 16; // chars; longer place names get a smaller font on the phone card
// Package cell bar turns red below this condition (heavy: the 4-star cap, passenger: the 3-star cap).
const PKG_DANGER: Record<PackageKind, number> = { normal: 0, fragile: 35, urgent: 0, heavy: 50, passenger: 40 };
const PKG_LABEL: Record<PackageKind, L10n> = {
  normal: S.lbl_fragile, fragile: S.lbl_fragile, urgent: S.lbl_urgent, heavy: S.lbl_heavy, passenger: S.lbl_passenger,
};
type Tone = 'good' | 'bad' | 'info' | 'late';

type Part = 'status' | 'order' | 'phone' | 'speed' | 'hint' | 'radio';
const VISIBLE: Record<GamePhase, Part[]> = {
  title: [],
  city: [],
  board: [],
  update: [],
  shiftEnd: [],
  paused: [], // replaced by the phase it was paused from
  continue: [],
  ftue: ['phone', 'speed', 'hint', 'order'], // the order strip shows only its target pointer here (CSS)
  driving: ['status', 'order', 'phone', 'speed', 'radio'],
  free: ['speed', 'radio'],
};

const TURN_SRC: Record<string, string> = {
  left: 'turn_left.svg',
  right: 'turn_right.svg',
  straight: 'straight.svg',
  uturn: 'uturn.svg',
  arrive_left: 'destination.svg',
  arrive_right: 'destination.svg',
};
const TURN_FB: Record<string, string> = {
  left: '↰', right: '↱', straight: '↑', uturn: '↶', arrive_left: '📍', arrive_right: '📍',
};

export function createHud(root: HTMLElement, onSkipResult?: () => void): Hud & {
  hit(points: number): void; receiptUntil(): number; setMinimapSource(graph: RoadGraph, info: () => NavMapInfo): void;
  radio: HTMLElement; // main moves it into the corner button row
} {
  const hud = el('div', 'hud', root);
  const flash = el('div', 'hud-flash', hud);

  // Status (top-left): one strip of icon + value cells (no text labels: the icons say what they are; the names stay
  // as hover titles and screen-reader labels), and the trust multiplier on its own chip under it, the one HUD element
  // that is always on screen for the whole shift (Dec 20).
  const status = el('div', 'hud-part hud-status', hud);
  const labels: [HTMLElement, L10n][] = [];
  const name = (e: HTMLElement, text: L10n) => {
    labels.push([e, text]);
    return e;
  };
  const strip = el('div', 'status-strip', status);
  const cell = (cls: string, text: L10n) => name(el('div', `st-cell ${cls}`, strip), text);
  const clockChip = cell('st-clock', S.lbl_shift);
  pic(ICON + 'timer.svg', '⏱', 'chip-ico', clockChip);
  const clockText = el('span', 'chip-val num', clockChip);
  const moneyChip = cell('st-money', S.lbl_cash);
  pic(ICON + 'cash.svg', '💵', 'chip-ico', moneyChip);
  const moneyText = el('span', 'chip-val num', moneyChip);
  const ratingChip = cell('st-rating', S.lbl_rating);
  pic(ICON + 'star.svg', '★', 'chip-ico', ratingChip);
  const ratingText = el('span', 'chip-val num', ratingChip);
  const healthChip = cell('st-health', S.lbl_car);
  pic(ICON + 'health.svg', '🔧', 'chip-ico', healthChip);
  const healthText = el('span', 'chip-val num', healthChip);
  // Trust multiplier: one bar segment per whole step up to the cap (quarter steps fill it).
  const trustChip = name(el('div', 'chip chip-trust', status), S.lbl_mult);
  pic(ICON + 'multiplier.svg', '🔥', 'chip-ico', trustChip);
  const trustText = el('span', 'chip-val num', trustChip);
  const trustBar = el('div', 'bar trust-bar', trustChip);
  const trustFill = el('div', 'bar-fill', trustBar);
  const trustStep = el('span', 'trust-step num', trustChip);
  const trustWhy = el('span', 'trust-why', trustChip);
  let trustMax = 0;

  // Order strip (top-centre): item, tip, package state, and the crow-flies pointer to the current target.
  const order = el('div', 'hud-part hud-order', hud);
  const orderItem = el('div', 'order-item', order);
  const orderRoute = el('div', 'order-route', order);
  const legPick = el('span', 'leg leg-pick', orderRoute);
  el('span', 'leg-arrow', orderRoute, '→');
  const legDrop = el('span', 'leg leg-drop', orderRoute);
  const tipBox = name(el('div', 'order-cell order-tip', order), S.lbl_tip);
  pic(ICON + 'coin.svg', '🪙', 'cell-ico', tipBox);
  const tipText = el('span', 'cell-val num', tipBox);
  const tipBar = el('div', 'bar bar-thin', tipBox);
  const tipFill = el('div', 'bar-fill', tipBar);
  const pkgBox = el('div', 'order-cell order-pkg', order);
  let pkgLabel: L10n = S.lbl_fragile;
  const pkgFragile = pic(ICON + 'fragile.svg', '🥚', 'cell-ico pkg-fragile', pkgBox);
  const pkgUrgent = pic(ICON + 'urgent.svg', '⏰', 'cell-ico pkg-urgent', pkgBox);
  const pkgHeavy = pic(ICON + 'heavy.svg', '📦', 'cell-ico pkg-heavy', pkgBox);
  const pkgPassenger = pic(ICON + 'passenger.svg', '🧍', 'cell-ico pkg-passenger', pkgBox);
  const pkgBar = el('div', 'bar bar-thin', pkgBox);
  const pkgFill = el('div', 'bar-fill', pkgBar);

  // YOLDAŞ phone (right)
  const phone = el('div', 'hud-part hud-phone', hud);
  el('div', 'phone-clamp', phone);
  const screen = el('div', 'phone-screen', phone);
  const bar = el('div', 'phone-bar', screen);
  pic('ui/brand/app_icon.png', '📍', 'phone-appicon', bar);
  el('span', 'phone-brand', bar, 'YOLDAŞ');
  const barClock = el('span', 'phone-barclock num', bar);
  const signal = el('span', 'phone-signal', bar);
  for (let i = 0; i < 4; i++) el('i', '', signal);
  const turn = el('div', 'phone-turn', screen);
  const turnImg = el('img', 'turn-img', turn);
  turnImg.alt = '';
  turnImg.onerror = () => turnImg.classList.add('missing');
  const turnFb = el('span', 'turn-fb', turn);
  const turnSide = el('span', 'turn-side', turn);
  const dist = el('div', 'phone-dist num', screen);
  const targetRow = el('div', 'phone-target', screen);
  const targetIco = el('img', 'target-ico', targetRow);
  targetIco.alt = '';
  targetIco.onerror = () => targetIco.classList.add('missing');
  const targetText = el('div', 'target-text', targetRow);
  const targetLabel = el('span', 'target-label', targetText);
  const targetName = el('span', 'target-name', targetText);
  const lock = el('div', 'phone-lock', turn);
  const deadScreen = el('div', 'phone-dead', screen);
  el('div', 'dead-batt', deadScreen);
  const deadText = el('div', 'dead-text', deadScreen);
  const face = el('div', 'phone-face', screen);
  const faceImg = el('img', 'face-img', face);
  faceImg.alt = '';
  faceImg.onerror = () => faceImg.classList.add('missing');
  const moodMeter = createMoodMeter(screen);
  const destPointer = createDestPointer(order);
  const minimap = createMinimap(hud);

  // Subtitles, speed, hint, toasts
  const sub = el('div', 'hud-sub', hud);
  const subWho = el('span', 'sub-who', sub);
  const subText = el('span', 'sub-text', sub);
  const speed = el('div', 'hud-part hud-speed', hud);
  const speedVal = el('span', 'speed-val num', speed);
  el('span', 'speed-unit', speed, 'km/h');
  const hint = el('div', 'hud-part hud-hint', hud);
  pic(ICON + 'wasd.svg', '⌨', 'hint-ico', hint);
  const hintText = el('span', 'hint-text', hint);
  // Standing at the door with something still to do (ActiveOrder.doorWait): says what, for as long as it lasts.
  const doorHint = el('div', 'hud-part hud-hint hud-door', hud);
  const doorHorn = el('span', 'hint-ico hint-horn', doorHint);
  doorHorn.innerHTML = HORN;
  const doorText = el('span', 'hint-text', doorHint);
  el('span', 'kbd', doorHint, 'H');
  // Car radio: one small button (tap / click = next station; B / N on the keyboard). The station name shows beside
  // it for a few seconds after a change, then folds away. Hidden while the radio is off. main puts it first in the
  // top-right corner row with the other small round buttons, off the road and out of the thumbs' way.
  const radio = el('button', 'hud-part hud-radio', hud);
  radio.type = 'button';
  pic('ui/icons/radio.svg', '', 'radio-ico', radio);
  const radioEq = el('span', 'radio-eq', radio);
  for (let i = 0; i < 3; i++) el('i', '', radioEq);
  const radioName = el('span', 'radio-name', radio);
  radio.onclick = () => stepRadio(1);
  let radioShown: number | null | undefined;
  let radioFold = 0;
  function updateRadio() {
    const st = radioStation();
    if (st === radioShown) return;
    setClass(radio, 'off', st === null);
    if (st !== null) {
      radioName.textContent = RADIO_NAMES[st];
      radio.classList.add('named');
      clearTimeout(radioFold);
      radioFold = window.setTimeout(() => radio.classList.remove('named'), RADIO_NAME_MS);
      if (radioShown != null) pulse(radio, [{ filter: 'brightness(1.4)' }, { filter: 'none' }], 400);
    }
    radioShown = st;
  }
  addEventListener('keydown', (e) => {
    if (e.repeat || e.ctrlKey || e.altKey || e.metaKey) return;
    if (e.code === 'KeyN') stepRadio(1);
    else if (e.code === 'KeyB') stepRadio(-1);
  });
  const toasts = el('div', 'hud-toasts', hud);
  const result = el('div', 'hud-result', hud);
  const slamBox = el('div', 'hud-slam', hud);

  const parts: Record<Part, HTMLElement> = { status, order, phone, speed, hint, radio };

  // A line already on screen keeps the language it was spoken in: hide it after a switch instead of showing a
  // stale Turkish line under an English UI.
  let staleSub: string | null = null;
  function relabel() {
    hintText.textContent = tx(S.hint_drive);
    for (const [e, text] of labels) {
      e.title = tx(text);
      e.setAttribute('aria-label', tx(text));
    }
    pkgBox.title = tx(pkgLabel);
    lock.textContent = `🔒 ${tx(S.premium_locked)}`;
    deadText.textContent = tx(S.phone_dead);
    radio.title = `${tx(SS.radio)} (B / N)`;
    radio.setAttribute('aria-label', tx(SS.radio));
  }
  relabel();
  onLangChange(() => {
    relabel();
    staleSub = sub.classList.contains('show') ? subText.textContent : null;
    last.delete(trustText); // its decimal mark
  });

  // ---- change-tracked writes: update() runs every frame, so touch the DOM only when a value changed ----
  const last = new Map<object, string | number | boolean>();
  function setText(e: HTMLElement, s: string) {
    if (last.get(e) !== s) {
      last.set(e, s);
      e.textContent = s;
    }
  }
  // Numeric fields: compare the number and build the string only when it changed (not a new string every frame).
  function setNum(e: HTMLElement, v: number, fmt: (v: number) => string) {
    if (last.get(e) !== v) {
      last.set(e, v);
      e.textContent = fmt(v);
    }
  }
  function setFrac(e: HTMLElement, f: number) {
    const v = Math.round(Math.max(0, Math.min(1, f)) * 200) / 200; // 0.5 % steps
    if (last.get(e) !== v) {
      last.set(e, v);
      e.style.setProperty('--v', String(v));
    }
  }
  function setClass(e: Element, cls: string, on: boolean) {
    if (e.classList.contains(cls) !== on) e.classList.toggle(cls, on);
  }
  function setSrc(img: HTMLImageElement, src: string) {
    if (last.get(img) !== src) {
      last.set(img, src);
      img.classList.remove('missing');
      img.src = src;
    }
  }

  // Previous frame's values: events are drained after the shift changed them, so these are the "before".
  let cur: ShiftState | null = null;
  let prevRating = 5;
  let prevMult = 1;
  let prevTipBonus = 0;
  let subKind = '';
  let wobble: Animation | null = null;
  let resultTimer = 0;
  let toldTells = new Set<TellKind>();
  let target: Place | null = null; // where the shift sends the car now: a stop on the way is neither end of the order

  let shownPhase: string = '';
  let ftueStart = 0;
  let hintDone = false;

  const isMenu = (p: GamePhase) => VISIBLE[p].length === 0;
  function applyPhase(s: ShiftState) {
    const effective = s.phase === 'paused' ? s.pausedFrom ?? 'driving' : s.phase;
    const key = `${effective}|${s.phase === 'paused'}`;
    if (key === shownPhase) return;
    if (effective === 'ftue' && !shownPhase.startsWith('ftue')) {
      ftueStart = performance.now();
      hintDone = false;
    }
    shownPhase = key;
    // Road feedback never outlives the drive: menus and a new shift start clean.
    if (isMenu(effective)) {
      clearToasts();
      clearSlam();
      clearTrustNote();
    }
    const vis = VISIBLE[effective];
    // The radio lives in the corner row, above the screens layer: it leaves with the pause instead of greying out.
    for (const p of Object.keys(parts) as Part[]) parts[p].classList.toggle('show', vis.includes(p) && !(p === 'radio' && s.phase === 'paused'));
    hud.classList.toggle('is-paused', s.phase === 'paused');
    hud.dataset.phase = effective;
  }

  function updateStatus(s: ShiftState) {
    setText(clockText, s.clockText);
    setNum(moneyText, Math.round(s.money), money);
    setNum(trustText, s.multiplier, multLabel);
    setFrac(trustFill, (s.multiplier - 1) / (s.mods.multMax - 1));
    if (trustMax !== s.mods.multMax) {
      trustMax = s.mods.multMax;
      trustBar.style.setProperty('--steps', String(Math.round(trustMax - 1)));
    }
    setClass(trustChip, 'hot', s.multiplier >= 3);
    setText(ratingText, decimal(s.rating, 1));
    setNum(healthText, Math.max(0, Math.round(s.health)), pct);
    setClass(healthChip, 'warn', s.health < 40);
    setClass(ratingChip, 'warn', s.rating < RATING_WARN);
  }

  function updateOrder(s: ShiftState) {
    const o = s.order;
    setClass(order, 'has-order', o !== null);
    if (!o) return;
    const offer = o.offer;
    if (last.get(orderItem) !== offer.id) {
      last.set(orderItem, offer.id);
      orderItem.textContent = '';
      if (offer.item.icon.includes('/')) pic(offer.item.icon, '📦', 'item-img', orderItem);
      else el('span', 'item-img fb', orderItem, offer.item.icon);
      setClass(pkgBox, 'show', offer.package !== 'normal');
      setClass(pkgFragile, 'show', offer.package === 'fragile');
      setClass(pkgUrgent, 'show', offer.package === 'urgent');
      setClass(pkgHeavy, 'show', offer.package === 'heavy');
      setClass(pkgPassenger, 'show', offer.package === 'passenger');
      pkgLabel = PKG_LABEL[offer.package];
      pkgBox.title = tx(pkgLabel);
    }
    setText(legPick, tx(offer.pickup.name));
    setText(legDrop, tx(offer.dropoff.name));
    setClass(legPick, 'active', o.phase === 'toPickup');
    setClass(legDrop, 'active', o.phase === 'toDropoff');

    const r = o.elapsed / Math.max(1, offer.expectedTime);
    setNum(tipText, Math.round(Math.max(0, o.tipNow * tipTrustMul(s.multiplier) * s.mods.tipMul + o.tipBonus)), money);
    setFrac(tipFill, offer.tipMax > 0 ? o.tipNow / offer.tipMax : 0);
    setClass(tipBox, 'danger', r > 1.5);
    if (offer.package === 'fragile' || offer.package === 'heavy' || offer.package === 'passenger') {
      setFrac(pkgFill, o.packageHealth / 100);
      setClass(pkgBox, 'danger', o.packageHealth < PKG_DANGER[offer.package]);
    } else if (offer.package === 'urgent') {
      setFrac(pkgFill, 1 - o.elapsed / (2 * offer.expectedTime));
      setClass(pkgBox, 'danger', r > 1.5);
    }
  }

  function updatePhone(v: HudView) {
    const nav: NavView = v.nav;
    const s = v.shift;
    setText(barClock, s.phase === 'free' ? '' : s.clockText);

    const icon = nav.icon;
    const hasTurn = icon in TURN_SRC;
    setClass(turn, 'empty', !hasTurn);
    if (hasTurn) {
      setSrc(turnImg, ICON + TURN_SRC[icon]);
      setText(turnFb, TURN_FB[icon]);
    }
    const sideText = icon === 'arrive_left' ? `◀ ${tx(S.side_left)}` : icon === 'arrive_right' ? `${tx(S.side_right)} ▶` : '';
    setText(turnSide, sideText);
    setClass(turn, 'arrive', sideText !== '');
    setClass(phone, 'glitch', nav.glitch);
    setClass(phone, 'recalc', icon === 'recalc');
    // Phone Dead twist: the navigator shows nothing; the card goes black with a low battery.
    setClass(phone, 'dead', s.mods.phoneDead);
    setClass(turn, 'locked', !!nav.locked);

    let distText = s.mods.oldMap ? '' : nav.distanceText ?? '';
    if (icon === 'recalc') distText = tx(S.recalculating);
    else if (icon === 'none' && !distText) distText = s.order ? '' : tx(S.no_route);
    setText(dist, distText);
    setClass(dist, 'small', icon === 'recalc' || icon === 'none');

    const o = s.order;
    const kind = nav.target ?? (o ? (o.phase === 'toPickup' ? 'pickup' : 'dropoff') : null);
    setClass(targetRow, 'show', kind !== null && o !== null);
    if (kind && o) {
      setSrc(targetIco, ICON + (kind === 'pickup' ? 'pickup.svg' : 'destination.svg'));
      setText(targetLabel, tx(kind === 'pickup' ? S.pickup : S.dropoff));
      const name = tx((target ?? (kind === 'pickup' ? o.offer.pickup : o.offer.dropoff)).name);
      setText(targetName, name);
      setClass(targetName, 'long', name.length > LONG_NAME);
      setClass(targetRow, 'is-pickup', kind === 'pickup');
    }

    moodMeter.update(nav);
    let faceSrc = 'idle.gif';
    let angry = false;
    if (nav.glitch) faceSrc = 'glitch.gif';
    else if (icon === 'recalc') faceSrc = 'recalc.gif';
    else if (v.subtitle && !v.subtitle.speaker) {
      const m = v.subtitle.mood;
      angry = m === 'angry';
      faceSrc = m === 'neutral' ? 'talking.gif' : `${angry ? 'annoyed' : m}.png`;
    }
    setSrc(faceImg, FACE + faceSrc);
    setClass(face, 'angry', angry);
  }

  const DOOR_TEXT: Record<DoorWait, L10n> = { horn: S.door_horn, coming: S.door_coming, basket: S.door_basket, stop: S.door_stop };
  function updateDoorHint(s: ShiftState) {
    const wait = s.phase === 'driving' && !s.cutscene ? s.order?.doorWait : undefined;
    setClass(doorHint, 'show', wait !== undefined);
    setClass(doorHint, 'horn', wait === 'horn');
    setClass(root, 'horn-call', wait === 'horn'); // the touch horn button glows (touch.css)
    if (wait) setText(doorText, tx(DOOR_TEXT[wait], { name: target ? tx(target.name) : '' }));
  }

  function update(v: HudView) {
    const s = v.shift;
    applyPhase(s);
    updateRadio();
    updateDoorHint(s);
    const ph = hud.dataset.phase;

    if (staleSub !== null && !(v.subtitle && sameLine(v.subtitle.text, staleSub))) staleSub = null;
    const subShown = v.subtitle !== null && staleSub === null;
    setClass(sub, 'show', subShown);
    if (v.subtitle && subShown) {
      const who = v.subtitle.speaker;
      setText(subWho, who ? who.label : tx(S.yoldas_prefix));
      const kind = who ? who.kind : 'yoldas';
      if (kind !== subKind) {
        subKind = kind;
        subWho.className = `sub-who sub-who--${kind}`;
      }
      setRich(subText, v.subtitle.text);
    }

    setNum(speedVal, Math.round(v.speedKmh), String);
    destPointer.update(v.nav, (ph === 'driving' || ph === 'ftue') && !s.mods.hidePointer);
    minimap.update(v.nav, ph === 'driving' && s.mods.minimap, s.mods.minimapFakes);

    if (ph === 'ftue') {
      setClass(order, 'has-order', v.nav.dest !== null && !s.mods.hidePointer);
      if (!hintDone && (v.speedKmh > HINT_HIDE_KMH || performance.now() - ftueStart > HINT_MS)) hintDone = true;
      setClass(hint, 'show', !hintDone);
    }
    if (ph === 'driving') {
      updateStatus(s);
      updateOrder(s);
    }
    if (ph === 'driving' || ph === 'ftue') updatePhone(v);

    if (ph === 'driving' && s.rating < RATING_WARN && prevRating >= RATING_WARN) {
      toast(tx(S.toast_rating_low), { kind: 'bad', ms: TELL_TOAST_MS, priority: 2 });
    }
    cur = s;
    prevRating = s.rating;
    prevMult = s.multiplier;
    if (s.order) {
      prevTipBonus = s.order.tipBonus;
    }
  }

  // subText holds the rendered line without its *emphasis* markers.
  function sameLine(raw: string, shown: string): boolean {
    return raw.replace(/\*/g, '') === shown;
  }

  // Lines mark emphasis with *asterisks*: render those words as <em> (text nodes only, no HTML parsing).
  function setRich(e: HTMLElement, s: string) {
    if (last.get(e) === s) return;
    last.set(e, s);
    e.textContent = '';
    s.split(/\*([^*]+)\*/).forEach((part, i) => {
      if (i % 2) el('em', '', e, part);
      else if (part) e.appendChild(document.createTextNode(part));
    });
  }

  // ---- result banner (delivery / cancel), shown while the shift holds on the road ----

  // A receipt: title, a big amount that counts up, optional star row, detail lines and a rubber stamp.
  type Receipt = { title: string; amount: number; stars?: number; lines: string[]; mult?: string; bonus?: string; stamp: string; portrait?: string };
  let countRaf = 0;
  let resultEnds = 0; // performance.now() when the receipt goes away; menus wait for it
  let resultAmount = '';
  let stampTimer = 0;
  function showResult(tone: Tone, r: Receipt) {
    result.textContent = '';
    result.className = `hud-result show result-${tone}${r.portrait ? ' with-face' : ''}`;
    // The customer's face sits beside the figures (sized off the screen height in CSS), so the card stays short.
    if (r.portrait) pic(r.portrait, '', 'result-face', el('div', 'result-face-box', result));
    const body = el('div', 'result-body', result);
    el('div', 'result-title', body, r.title);
    const big = el('div', 'result-big num', body, r.amount > 0 ? `+${money(0)}` : money(0));
    resultAmount = r.amount > 0 ? `+${money(r.amount)}` : money(0);
    if (r.stars !== undefined) {
      const row = el('div', 'result-stars', body);
      for (let i = 0; i < 5; i++) {
        const st = el('span', `rstar${i < r.stars ? ' on' : ''}`, row, i < r.stars ? '★' : '☆');
        st.style.animationDelay = `${250 + i * STAR_POP_MS}ms`;
      }
    }
    const lines = el('div', 'result-lines', body);
    r.lines.forEach((l, i) => {
      const line = el('div', 'result-line', lines, l);
      if (i > 0) return;
      if (r.mult) el('span', 'result-mult', line, ` (${r.mult})`);
      if (r.bonus) el('div', 'result-line result-bonus', lines, r.bonus); // what trusting YOLDAŞ paid: the folded receipt keeps it
    });
    el('div', `result-stamp stamp-${tone}`, result, r.stamp);
    clearTimeout(stampTimer);
    stampTimer = window.setTimeout(() => playSfx('stamp'), STAMP_SFX_MS);
    cancelAnimationFrame(countRaf);
    if (r.amount > 0) {
      const t0 = performance.now();
      let lastCoin = 0;
      const tick = (now: number) => {
        const k = Math.min((now - t0) / COUNT_UP_MS, 1);
        big.textContent = `+${money(r.amount * (1 - (1 - k) ** 3))}`;
        if (now - lastCoin >= COIN_TICK_MS && k < 1) {
          lastCoin = now;
          playSfx('coin', 0.5);
        }
        if (k < 1) countRaf = requestAnimationFrame(tick);
      };
      countRaf = requestAnimationFrame(tick);
    }
    hud.classList.add('has-result');
    clearTimeout(resultTimer);
    resultTimer = window.setTimeout(hideResult, RESULT_MS);
    resultEnds = performance.now() + RESULT_MS;
  }

  function hideResult() {
    resultEnds = 0;
    clearTimeout(resultTimer);
    clearTimeout(stampTimer);
    cancelAnimationFrame(countRaf);
    result.classList.remove('show', 'docked');
    hud.classList.remove('has-result');
  }

  // The hold on the road is over: the menu opens at once, with the receipt folded to one line over it.
  function dockResult() {
    resultEnds = 0;
    clearTimeout(resultTimer);
    clearTimeout(stampTimer);
    cancelAnimationFrame(countRaf);
    result.querySelector('.result-big')!.textContent = resultAmount;
    result.classList.add('docked');
    hud.classList.remove('has-result');
    resultTimer = window.setTimeout(hideResult, DOCK_MS);
  }

  // A big rubber stamp slammed across the middle of the screen (fake road, smashed package). One at a time: a
  // stamp of lower priority than the one still up is dropped, otherwise the new one replaces it.
  let slamAnim: Animation | null = null;
  let slamPriority = 0;
  let slamCause: Cause | null = null;
  function slam(text: string, tone: Tone, o: { sub?: string; icon?: string; priority?: number; cause?: Cause | null } = {}) {
    const { sub, icon } = o;
    const priority = o.priority ?? 1;
    if (slamAnim?.playState === 'running' && slamPriority > priority) return;
    slamAnim?.cancel();
    slamPriority = priority;
    slamCause = o.cause ?? null;
    slamBox.textContent = '';
    slamBox.className = `hud-slam slam-${tone}`;
    if (icon?.includes('/')) pic(icon, '📦', 'slam-ico', slamBox);
    else if (icon) el('span', 'slam-ico fb', slamBox, icon);
    el('div', 'slam-text', slamBox, text);
    playSfx('stamp', 0.7);
    if (sub) el('div', 'slam-sub', slamBox, sub);
    slamAnim = slamBox.animate(
      [
        { opacity: 0, transform: 'translate(-50%, -50%) rotate(-8deg) scale(2.4)' },
        { opacity: 1, transform: 'translate(-50%, -50%) rotate(-8deg) scale(0.92)', offset: 0.08 },
        { opacity: 1, transform: 'translate(-50%, -50%) rotate(-8deg) scale(1)', offset: 0.14 },
        { opacity: 1, transform: 'translate(-50%, -50%) rotate(-8deg) scale(1)', offset: 0.8 },
        { opacity: 0, transform: 'translate(-50%, -50%) rotate(-8deg) scale(1.05)' },
      ],
      { duration: SLAM_MS, easing: 'ease-out', fill: 'both' },
    );
    // Cancel (back to the hidden base style) on finish, and on a timer in case the animation never finishes
    // (a stalled document timeline would otherwise leave the stamp on screen for good).
    const anim = slamAnim;
    anim.onfinish = () => anim.cancel();
    window.setTimeout(() => anim.cancel(), SLAM_MS + 500);
  }

  function clearSlam(cause?: Cause) {
    if (!slamAnim || (cause && slamCause !== cause)) return;
    slamAnim.cancel();
    slamAnim = null;
  }

  // The order is over: its stamp and toasts are out of date.
  function orderOver() {
    clearSlam('order');
    clearToasts('order');
  }

  const ratingLine = (after: number) => `${tx(S.res_rating)} ${decimal(prevRating, 1)} → ${decimal(after, 1)}`;

  function deliveredBanner(r: DeliveryResult) {
    const ftue = cur?.phase === 'ftue';
    const mult = prevMult > 1 ? tx(S.meta_trust, { m: multLabel(prevMult) }) : undefined;
    const lines = [`${tx(S.fare)} ${money(r.fare)} · ${tx(S.res_tip)} ${money(r.tip)}`];
    const bonus = Math.round(r.trustBonus) > 0 ? `${tx(S.res_trust_bonus)} +${money(r.trustBonus)}` : undefined;
    if (r.offer.package === 'fragile') {
      lines.push(r.ruined ? tx(S.res_pkg_ruined) : `${tx(S.res_pkg)} ${pct(Math.round(r.condition))}`);
    } else if (r.offer.package === 'heavy') {
      lines.push(`${tx(S.res_condition)} ${pct(Math.round(r.condition))}`);
    } else if (r.offer.package === 'passenger') {
      lines.push(`${tx(S.res_comfort)} ${pct(Math.round(r.condition))}`);
    }
    if (r.late && r.lateBy > 0) lines.push(tx(S.res_late_by, { t: mmss(r.lateBy) }));
    if (Math.round(prevTipBonus) !== 0) lines.push(`${tx(S.res_tip_bonus)} ${signedMoney(prevTipBonus)}`);
    if (ftue) lines.push(tx(S.res_ftue));
    else if (cur) lines.push(ratingLine(cur.rating));
    // Tone, title and stamp all come from the same facts, so a late delivery never reads as a clean one and the
    // FTUE hire always reads as a win whatever its stars.
    let tone: Tone, title: L10n, stamp: L10n;
    if (ftue) [tone, title, stamp] = ['good', S.hired_title, S.hired_stamp];
    else if (r.ruined) [tone, title, stamp] = ['bad', S.toast_ruined, S.stamp_ruined];
    else if (r.late) [tone, title, stamp] = ['late', S.res_late, S.stamp_late];
    else if (r.stars <= 2) [tone, title, stamp] = ['bad', S.res_delivered, S.stamp_meh];
    else [tone, title, stamp] = [r.stars >= 4 ? 'good' : 'info', S.res_delivered, S.stamp_delivered];
    // customerPortrait is being added on the gameplay side; read it optionally until then.
    const face = (r as DeliveryResult & { customerPortrait?: string }).customerPortrait;
    showResult(tone, {
      title: tx(title), amount: r.fare + r.tip, stars: r.stars, lines, mult, bonus, stamp: tx(stamp),
      portrait: face ? `ui/customers/${face}_${r.stars <= 2 ? 'angry' : 'happy'}.png` : undefined,
    });
  }

  function cancelledBanner(fled: boolean) {
    const lines = [tx(fled ? S.res_cancel_fled : S.res_cancel_body)];
    if (cur) lines.push(ratingLine(cur.rating));
    if (prevMult > 1) lines.push(tx(S.toast_mult_lost));
    showResult('bad', { title: tx(S.toast_cancelled), amount: 0, lines, stamp: tx(S.stamp_cancelled) });
  }

  function hit(points: number) {
    flash.animate([{ opacity: 0.45 }, { opacity: 0 }], { duration: 380, easing: 'ease-out' });
    pulse(healthChip, [{ transform: 'scale(1)' }, { transform: 'scale(1.25)' }, { transform: 'scale(1)' }], 400);
    if (points >= HIT_TOAST_MIN) toast(tx(S.toast_hit, { n: Math.round(points) }), { icon: 'health.svg', kind: 'bad' });
  }

  // ---- events: toasts and one-shot animations ----

  // priority: 0 flavour (money, multiplier up), 1 default, 2 must-read (tells, warnings).
  // cause 'order': goes away when the order ends.
  type Cause = 'order';
  type Toast = { node: HTMLElement; main: string; priority: number; cause: Cause | null; timer: number };
  let shownToasts: Toast[] = [];

  function removeToast(t: Toast) {
    clearTimeout(t.timer);
    t.node.remove();
    shownToasts = shownToasts.filter((x) => x !== t);
  }

  function clearToasts(cause?: Cause) {
    for (const t of shownToasts) if (!cause || t.cause === cause) removeToast(t);
  }

  // icon: a file under ui/icons/ (has a '.') or an emoji.
  function toast(
    main: string,
    opts: { sub?: string; icon?: string; kind?: 'good' | 'bad' | 'info'; ms?: number; priority?: number; cause?: Cause } = {},
  ) {
    const priority = opts.priority ?? 1;
    const same = shownToasts.find((t) => t.main === main); // the same message again restarts it, never a copy
    if (same) removeToast(same);
    const max = viewport.h < SHORT_SCREEN ? TOAST_MAX_SHORT : TOAST_MAX;
    while (shownToasts.length >= max) {
      const weakest = shownToasts.reduce((a, b) => (b.priority < a.priority ? b : a)); // oldest among equals
      if (weakest.priority > priority) return;
      removeToast(weakest);
    }
    const node = el('div', `toast toast-${opts.kind ?? 'info'}`, toasts);
    const ms = opts.ms ?? TOAST_MS;
    node.style.animationDuration = `${ms}ms`;
    if (opts.icon?.includes('.')) pic(ICON + opts.icon, '', 'toast-ico', node);
    else if (opts.icon) el('span', 'toast-ico fb', node, opts.icon);
    const body = el('div', 'toast-body', node);
    el('div', 'toast-main', body, main);
    if (opts.sub) el('div', 'toast-sub', body, opts.sub);
    const t: Toast = { node, main, priority, cause: opts.cause ?? null, timer: 0 };
    t.timer = window.setTimeout(() => removeToast(t), ms);
    shownToasts.push(t);
  }

  function pulse(e: HTMLElement, frames: Keyframe[], ms: number) {
    e.animate(frames, { duration: ms, easing: 'cubic-bezier(.2,.9,.3,1.3)' });
  }

  function shake(strength: number) {
    const k = Math.max(0, Math.min(1, strength));
    if (k <= 0) return;
    const d = 0.15 + 0.6 * k; // em
    hud.animate(
      [
        { transform: 'translate(0, 0)' },
        { transform: `translate(${-d}em, ${d * 0.5}em)` },
        { transform: `translate(${d}em, ${-d * 0.4}em)` },
        { transform: `translate(${-d * 0.6}em, ${-d * 0.3}em)` },
        { transform: `translate(${d * 0.4}em, ${d * 0.2}em)` },
        { transform: 'translate(0, 0)' },
      ],
      { duration: SHAKE_MS, easing: 'linear' },
    );
    flash.animate([{ opacity: 0.2 + 0.5 * k }, { opacity: 0 }], { duration: 300 + 300 * k, easing: 'ease-out' });
  }

  function pkgWobble(strength: number) {
    const a = 6 + 14 * Math.max(0, Math.min(1, strength)); // deg
    wobble?.cancel();
    wobble = pkgBox.animate(
      [
        { transform: 'rotate(0) scale(1)' },
        { transform: `rotate(${-a}deg) scale(1.12)` },
        { transform: `rotate(${a * 0.7}deg) scale(1.06)` },
        { transform: `rotate(${-a * 0.35}deg) scale(1.02)` },
        { transform: 'rotate(0) scale(1)' },
      ],
      { duration: WOBBLE_MS, easing: 'ease-out' },
    );
  }

  function urgentTick(level: 1 | 2) {
    const bg = level === 2 ? '#e8826f' : '#ffd9a0';
    const frames: Keyframe[] = [{ transform: 'scale(1)' }, { transform: 'scale(1.18)', background: bg }, { transform: 'scale(1)' }];
    pulse(tipBox, frames, 500);
    if (pkgBox.classList.contains('show')) pulse(pkgBox, frames, 500);
  }

  // ---- trust chip note: the step beside the value, and why ----
  const whyShown = readJSON<Partial<Record<MultReason, number>>>(TRUST_WHY_KEY, {});
  let trustTimer = 0;
  function clearTrustNote() {
    clearTimeout(trustTimer);
    trustChip.classList.remove('gain', 'loss', 'why');
  }
  function trustNote(tone: 'gain' | 'loss', step: string, why: string, ms: number) {
    clearTrustNote();
    trustStep.textContent = step;
    trustWhy.textContent = why;
    trustChip.classList.add(tone);
    if (why) trustChip.classList.add('why');
    trustTimer = window.setTimeout(clearTrustNote, ms);
  }
  // The intro teaches with these, so there the reason always shows and does not count.
  function explainGain(reason: MultReason): boolean {
    if (root.classList.contains('intro-on')) return true;
    const n = whyShown[reason] ?? 0;
    if (n >= TRUST_WHY_TIMES) return false;
    whyShown[reason] = n + 1;
    writeJSON(TRUST_WHY_KEY, whyShown);
    return true;
  }

  function tipFloat(delta: number) {
    const f = el('span', `tip-float num ${delta > 0 ? 'up' : 'down'}`, tipBox, signedMoney(delta));
    f.animate(
      [
        { opacity: 0, transform: 'translate(-50%, 0.4em) scale(0.8)' },
        { opacity: 1, transform: 'translate(-50%, -0.6em) scale(1.1)', offset: 0.2 },
        { opacity: 1, transform: 'translate(-50%, -1.6em) scale(1)', offset: 0.75 },
        { opacity: 0, transform: 'translate(-50%, -2.4em) scale(1)' },
      ],
      { duration: TIP_FLOAT_MS, easing: 'ease-out' },
    ).onfinish = () => f.remove();
    pulse(tipBox, [{ transform: 'scale(1)' }, { transform: 'scale(1.15)' }, { transform: 'scale(1)' }], 350);
  }

  function event(e: NavEvent | ShiftEvent | HudFx) {
    switch (e.type) {
      case 'toast':
        toast(tx(e.text, e.params), { sub: e.sub ? tx(e.sub, e.params) : undefined, icon: e.icon, kind: e.tone });
        break;
      case 'wrongDoor':
        toast(tx(S.toast_wrong_door), { kind: 'bad' });
        break;
      case 'shake':
        shake(e.strength);
        break;
      case 'pkgWobble':
        pkgWobble(e.strength);
        break;
      case 'urgentTick':
        urgentTick(e.level);
        break;
      case 'tipAdjust':
        if (cur?.phase === 'driving') tipFloat(e.delta);
        break;
      case 'penalty':
        toast(tx(S.toast_ped, { n: decimal(e.amount, 2) }), { icon: '🚶', kind: 'bad' });
        flash.animate([{ opacity: 0.35 }, { opacity: 0 }], { duration: 380, easing: 'ease-out' });
        break;
      case 'delivered':
        orderOver();
        deliveredBanner(e.result);
        break;
      case 'pickedUp':
        toast(tx(e.ride ? S.toast_boarded : S.toast_picked), { icon: 'pickup.svg', kind: 'good', cause: 'order' });
        break;
      case 'cancelled':
        orderOver();
        cancelledBanner(!!e.fled);
        break;
      case 'target':
        target = e.place;
        break;
      case 'told': {
        const tell = e.command.tell;
        if (tell && cur?.phase === 'driving' && !toldTells.has(tell)) {
          toldTells.add(tell);
          toast(tx(S.tell_spotted), { sub: tx(S[`tell_${tell}`]), kind: 'info', ms: TELL_TOAST_MS, priority: 2 });
        }
        break;
      }
      case 'packageRuined': {
        const item = cur?.order?.offer.item;
        slam(tx(S.stamp_smashed), 'bad', { sub: item ? tx(item.name) : tx(S.toast_ruined), icon: item?.icon, priority: 2, cause: 'order' });
        break;
      }
      case 'multiplier': {
        if (cur?.phase === 'ftue') break; // the tutorial hides the status chips and teaches lies its own way
        if (e.delta > 0) {
          const whole = Math.floor(e.value) > Math.floor(e.value - e.delta);
          pulse(trustChip, [{ transform: 'scale(1)' }, { transform: `scale(${whole ? 1.3 : 1.12})` }, { transform: 'scale(1)' }], whole ? 700 : 450);
          const why = explainGain(e.reason) ? tx(e.reason === 'dodge' ? S.trust_why_dodge : S.trust_why_truth) : '';
          trustNote('gain', stepLabel(e.delta), why, why ? TRUST_WHY_MS : TRUST_STEP_MS);
        } else {
          pulse(
            trustChip,
            [
              { transform: 'translateX(0)', filter: 'grayscale(1)' },
              { transform: 'translateX(-6px)', filter: 'grayscale(1)' },
              { transform: 'translateX(6px)', filter: 'grayscale(1)' },
              { transform: 'translateX(-4px)', filter: 'grayscale(1)' },
              { transform: 'translateX(0)', filter: 'grayscale(0)' },
            ],
            700,
          );
          // A cancel says it on its own banner; a trust broken at ×1 is still named, so the lesson lands.
          if (e.reason === 'lie' || e.reason === 'ignored') {
            const why = tx(e.reason === 'lie' ? S.trust_lost_lie : S.trust_lost_ignored);
            trustNote('loss', '', `${why} ${tx(e.delta < 0 ? S.trust_fell : S.trust_stays)}`, TRUST_LOST_MS);
          } else if (e.reason === 'detour' || e.reason === 'forgiven') {
            const step = e.delta < 0 ? stepLabel(e.delta) : '';
            trustNote('loss', step, tx(e.reason === 'detour' ? S.trust_lost_detour : S.trust_lost_forgiven), TRUST_LOST_MS);
          }
        }
        break;
      }
      case 'money':
        if (e.reason === 'discovery') toast(tx(S.toast_report, { n: Math.round(e.amount) }), { icon: 'report.svg', kind: 'good', priority: 0 });
        else if (e.reason === 'ad') toast(tx(S.toast_ad, { n: Math.round(e.amount) }), { kind: 'info', priority: 0 });
        else if (e.reason === 'drift' && e.amount >= 1) toast(tx(S.toast_drift_cash, { n: Math.round(e.amount) }), { icon: 'drift.svg', kind: 'good', priority: 0 });
        break; // 'repair': the mechanic prompt shows the spending
      case 'fakeRoadHit':
        flash.animate([{ opacity: 0.55 }, { opacity: 0 }], { duration: 500, easing: 'ease-out' });
        slam(tx(S.stamp_not_road), 'bad', { cause: cur?.order ? 'order' : null });
        break;
      case 'phase':
        if (e.phase === 'shiftEnd' || e.phase === 'continue' || e.phase === 'title' || e.phase === 'free') {
          clearToasts();
          clearSlam();
          clearTrustNote();
          hideResult();
        } else if (result.classList.contains('docked')) hideResult();
        else if ((e.phase === 'update' || e.phase === 'board') && result.classList.contains('show')) dockResult();
        if (e.phase === 'shiftEnd') toldTells = new Set();
        break;
      default:
        break;
    }
  }

  // Tap the receipt to skip it and the shift's hold behind it.
  result.addEventListener('pointerdown', () => {
    hideResult();
    onSkipResult?.();
  });

  return { update, event, hit, receiptUntil: () => resultEnds, setMinimapSource: minimap.setSource, radio };
}

// "Press R" while the car lies on its roof or side (car.isFlipped); names the pad's Y when the pad was driven last.
// Styled and placed as the FTUE hint (gone by then), which touch hides: there touch.ts pulses the reset button instead.
export function createFlipPrompt(root: HTMLElement): (on: boolean) => void {
  const box = el('div', 'hud-part hud-hint', root);
  el('span', 'hint-ico fb', box, '⟲');
  const text = el('span', 'hint-text', box);
  let pad = false;
  let shown = false;
  const relabel = () => (text.textContent = tx(pad ? S.flip_prompt_pad : S.flip_prompt_key));
  relabel();
  onLangChange(relabel);
  return (on) => {
    if (on && usingPad() !== pad) {
      pad = usingPad();
      relabel();
    }
    if (on === shown) return;
    shown = on;
    box.classList.toggle('show', on);
  };
}
