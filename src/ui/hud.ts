import './ui.css';
import { createGoalChip } from './goalView';
import type {
  DeliveryResult, DoorWait, GamePhase, Hud, HudFx, HudView, L10n, NavEvent, NavMapInfo, NavView, Place, RoadGraph, ShiftEvent, ShiftState, TipReason, UpdateDef,
} from '../game/types';
import { getLang, onLangChange, tx } from '../game/lang';
import { S } from './strings';
import { playSfx } from '../sfx';
import { RADIO_NAMES, radioStation, stepRadio } from '../audio';
import { SS } from './settingsPanel';
import { createForkArrow, plateName } from './forkArrow';
import { createDestPointer } from './destPointer';
import { createLoadArt } from './loadArt';
import { createUpdateFx } from './updateFx';
import { cardPic } from './pics';
import { createMoodMeter } from './moodMeter';
import { createMinimap } from './minimap';
import { usingPad } from '../input';
import { isNumber, readJSON, recordOf, writeJSON } from '../storage';
import { HORN } from './touch';
import { viewport } from './viewport';
import { decimal } from './format';
import { yoldasPic } from './yoldasLook';
import { itemEmoji } from '../game/orders';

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
const signed = (n: number) => `${n < 0 ? '−' : '+'}${Math.abs(Math.round(n))}`;

// ---------- HUD ----------

const ICON = 'ui/icons/';
const TOAST_MS = 1600;
const CARD_TOAST_MS = 2000;
const CARD_GAP_MS = 30000; // small card money adds up this long, or until the delivery, before it is told
const HINT_MS = 10000;
const HINT_HIDE_KMH = 8;
const RESULT_MS = 4000; // at most: the shift's hold ends it earlier (dockResult), and the next menu (screens.ts) waits for it
const DOCK_MS = 2600; // the receipt's last line over that menu, for whoever had no time to read it on the road
const TIP_NOTE_MS = 2000; // why the tip just moved, beside the tip and the safe
const TIP_TOLD_KEY = 'mfh.tipTold.v2'; // how often each reason was explained, ever
const LIE_NOTE_MS = 2800; // how a lie ended: the same note, bigger and longer
const WALL_NOTE_MS = 5000; // ...and the career's first, painted one
const LIE_TOLD_TIMES = 2; // with what the safe is for, the first times
const SAFE_COUNT_MS = 450; // the safe's figure runs to its new value
const COIN_FLY_MS = 550; // tip → safe and back
const WARN_TOAST_MS = 4500;
const OVERTIME_TOAST_MS = 4000;
const OVERTIME_WARN = 20; // s left
const MORE_TOAST_MS = 2000; // one of two orders is over
const HIT_TOAST_MIN = 3; // HP; smaller hits only flash
const RATING_WARN = 3.5;
const SHAKE_MS = 300;
const WOBBLE_MS = 450;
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
const LOAD_POP_MS = 900;
type Tone = 'good' | 'bad' | 'info' | 'late';

type Part = 'status' | 'order' | 'phone' | 'speed' | 'hint' | 'radio';
const VISIBLE: Record<GamePhase, Part[]> = {
  title: [],
  city: [],
  board: [],
  update: [],
  cards: [],
  shiftEnd: [],
  week: [],
  finale: [],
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
  // as hover titles and screen-reader labels). Under it the job's running tip and YOLDAŞ's safe, and beside them, for
  // two seconds, why the tip just moved.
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
  const tipRow = el('div', 'tip-row', status);
  const loadBox = el('div', 'load-box', tipRow); // the live drawing of what is in the car
  const tipChip = name(el('div', 'chip chip-tip', tipRow), S.lbl_tip);
  pic(ICON + 'coin.svg', '🪙', 'chip-ico', tipChip);
  const tipBody = el('span', 'chip-body', tipChip);
  const tipName = el('span', 'chip-name', tipBody);
  const tipText = el('span', 'chip-val num', tipBody);
  const safeChip = name(el('div', 'chip chip-safe', tipRow), S.lbl_safe);
  pic(ICON + 'safe.svg', '🔒', 'chip-ico', safeChip);
  const safeBody = el('span', 'chip-body', safeChip);
  const safeName = el('span', 'chip-name', safeBody);
  const safeText = el('span', 'chip-val num', safeBody);
  const goalChip = createGoalChip(tipRow);
  const tipNote = el('div', 'tip-note', tipRow);
  const noteMain = el('span', 'tip-note-main', tipNote);
  const noteSub = el('span', 'tip-note-sub', tipNote);

  // Order strip (top-centre): item, package state, and the crow-flies pointer to the current target.
  const order = el('div', 'hud-part hud-order', hud);
  const orderItem = el('div', 'order-item', order);
  const orderLast = el('span', 'order-last', order); // Last Order card: this delivery pays double
  const orderRoute = el('div', 'order-route', order);
  const legPick = el('span', 'leg leg-pick', orderRoute);
  el('span', 'leg-arrow', orderRoute, '→');
  const legDrop = el('span', 'leg leg-drop', orderRoute);
  const pkgBox = el('div', 'order-cell order-pkg', order);
  pic(ICON + 'urgent.svg', '⏰', 'cell-ico', pkgBox);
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
  const drawFork = createForkArrow(turn);
  const dist = el('div', 'phone-dist num', screen);
  const targetRow = el('div', 'phone-target', screen);
  const targetIco = el('img', 'target-ico', targetRow);
  targetIco.alt = '';
  targetIco.onerror = () => targetIco.classList.add('missing');
  const targetText = el('div', 'target-text', targetRow);
  const targetLabel = el('span', 'target-label', targetText);
  const targetName = el('span', 'target-name', targetText);
  const street = el('div', 'phone-street', screen);
  const lock = el('div', 'phone-lock', turn);
  const deadScreen = el('div', 'phone-dead', screen);
  el('div', 'dead-batt', deadScreen);
  const deadText = el('div', 'dead-text', deadScreen);
  const face = el('div', 'phone-face', screen);
  const faceImg = el('img', 'face-img', face);
  faceImg.alt = '';
  faceImg.onerror = () => faceImg.classList.add('missing');
  const moodMeter = createMoodMeter(screen);
  const orderSecond = el('div', 'order-second', order); // two orders at once: the one that is not next
  const destPointer = createDestPointer(order);
  const minimap = createMinimap(hud);
  const updateFx = createUpdateFx(hud, phone, screen);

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
    tipName.textContent = tx(S.lbl_tip);
    safeName.textContent = tx(S.chip_safe);
    pkgBox.title = tx(S.lbl_urgent);
    lock.textContent = '';
    pic('ui/items/lock.webp', '🔒', 'lock-ico', lock);
    lock.append(tx(S.premium_locked));
    deadText.textContent = tx(S.phone_dead);
    orderLast.textContent = tx(S.last_order);
    radio.title = `${tx(SS.radio)} (B / N)`;
    radio.setAttribute('aria-label', tx(SS.radio));
  }
  relabel();
  onLangChange(() => {
    relabel();
    last.delete(healthText); // %100 / 100%
    staleSub = sub.classList.contains('show') ? subText.textContent : null;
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
  let prevPassengerTip = 0;
  let subKind = '';
  let wobble: Animation | null = null;
  let resultTimer = 0;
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
      clearTipNote();
    }
    const vis = VISIBLE[effective];
    // The radio lives in the corner row, above the screens layer: it leaves with the pause instead of greying out.
    for (const p of Object.keys(parts) as Part[]) parts[p].classList.toggle('show', vis.includes(p) && !(p === 'radio' && s.phase === 'paused'));
    hud.classList.toggle('is-paused', s.phase === 'paused');
    hud.dataset.phase = effective;
  }

  function updateStatus(s: ShiftState) {
    const over = s.overtime !== null;
    setText(clockText, over ? tx(S.overtime_clock, { t: mmss(s.overtime!) }) : s.clockText); // what is left of the overtime
    setClass(clockChip, 'overtime', over);
    setClass(clockChip, 'warn', over && s.overtime! < OVERTIME_WARN);
    setNum(moneyText, Math.round(s.money), money);
    if (s.week) setFrac(moneyChip, (s.week.earned + s.money + s.spent) / s.week.target); // a thin line under the cash: the week so far
    setClass(moneyChip, 'wk-on', s.week !== null);
    setClass(tipChip, 'off', !s.order && !tipText.textContent); // nothing to show before the first order
    if (s.order) {
      setNum(tipText, s.order.tip, money);
      setClass(tipChip, 'full', s.order.tip >= s.mods.tipCap);
      setClass(tipChip, 'danger', s.order.elapsed > s.order.offer.expectedTime);
    }
    if (performance.now() >= safeHold) setNum(safeText, s.safe, money);
    setText(ratingText, decimal(s.rating, 1));
    setNum(healthText, Math.max(0, Math.round(s.health)), pct);
    setClass(healthChip, 'warn', s.health < 40);
    setClass(ratingChip, 'warn', s.rating < RATING_WARN);
  }

  let drawLoad: ReturnType<typeof createLoadArt> | null = null; // from the pickup on

  function updateOrder(s: ShiftState) {
    const o = s.order;
    setClass(order, 'has-order', o !== null);
    setClass(loadBox, 'show', !!o?.load && o.phase === 'toDropoff');
    if (!o) return;
    const offer = o.offer;
    setClass(orderLast, 'show', s.lastOrder && !s.second);
    if (last.get(orderItem) !== offer.id) {
      last.set(orderItem, offer.id);
      orderItem.textContent = '';
      pic(offer.item.icon, itemEmoji(offer.item), 'item-img', orderItem);
      drawLoad = null;
      // A load shows its own state in the drawing and a passenger on their card (ui/passengerCard.ts); only a deadline needs the bar.
      setClass(pkgBox, 'show', !o.load && offer.package === 'urgent');
    }
    if (o.load && o.phase === 'toDropoff') {
      if (!drawLoad) {
        loadBox.textContent = '';
        drawLoad = createLoadArt(loadBox, o.load);
        loadBox.classList.toggle('wide', loadBox.querySelector('.wide') !== null);
      }
      drawLoad(o.load);
    }
    const second = s.second?.offer;
    if (last.get(orderSecond) !== (second?.id ?? -1)) {
      last.set(orderSecond, second?.id ?? -1);
      setClass(orderSecond, 'show', second !== undefined);
      orderSecond.textContent = '';
      if (second) {
        orderSecond.title = tx(S.also_aboard, { item: tx(second.item.name) });
        pic(second.item.icon, itemEmoji(second.item), 'second-img', orderSecond);
      }
    }
    setClass(orderSecond, 'aboard', s.second?.phase === 'toDropoff');
    setText(legPick, tx(offer.pickup.name));
    setText(legDrop, tx(offer.dropoff.name));
    setClass(legPick, 'active', o.phase === 'toPickup');
    setClass(legDrop, 'active', o.phase === 'toDropoff');

    const r = o.elapsed / Math.max(1, offer.expectedTime);
    if (offer.package === 'urgent') {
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
    const bend = nav.bend && (icon === 'left' || icon === 'right') ? tx(S[`${nav.bend}_${icon}`]) : '';
    const plate = nav.earnest ? tx(S.uturn_earnest) : nav.street ? plateName(nav.street) : bend;
    setText(street, plate);
    setClass(phone, 'named', plate !== '');
    if (!drawFork(nav.icon === 'uturn' ? 'uturn' : nav.fork ?? null) && hasTurn) {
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
    setSrc(faceImg, yoldasPic(faceSrc));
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
    destPointer.update(v.nav, ph === 'driving' || ph === 'ftue');
    minimap.update(v.nav, ph === 'driving' && s.mods.minimap);
    updateFx(v);

    if (ph === 'ftue') {
      setClass(order, 'has-order', v.nav.dest !== null);
      if (!hintDone && (v.speedKmh > HINT_HIDE_KMH || performance.now() - ftueStart > HINT_MS)) hintDone = true;
      setClass(hint, 'show', !hintDone);
    }
    if (ph === 'driving') {
      updateStatus(s);
      updateOrder(s);
      goalChip.update(noteReason !== null || !s.order || !!s.cutscene || hud.classList.contains('has-result'));
    }
    if (ph === 'driving' || ph === 'ftue') updatePhone(v);

    if (ph === 'driving' && s.rating < RATING_WARN && prevRating >= RATING_WARN) {
      toast(tx(S.toast_rating_low), { kind: 'bad', ms: WARN_TOAST_MS, priority: 2 });
    }
    cur = s;
    prevRating = s.rating;
    if (s.order) prevPassengerTip = s.order.passengerTip;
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
  type Receipt = { title: string; amount: number | null; // null: no money line
    stars?: number; lines: string[]; stamp: string; portrait?: string };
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
    const amount = r.amount ?? 0;
    const big = el('div', 'result-big num', body, amount > 0 ? `+${money(0)}` : money(0));
    big.hidden = r.amount === null;
    resultAmount = amount > 0 ? `+${money(amount)}` : money(0);
    if (r.stars !== undefined) {
      const row = el('div', 'result-stars', body);
      for (let i = 0; i < 5; i++) {
        const st = el('span', `rstar${i < r.stars ? ' on' : ''}`, row, i < r.stars ? '★' : '☆');
        st.style.animationDelay = `${250 + i * STAR_POP_MS}ms`;
      }
    }
    const lines = el('div', 'result-lines', body);
    for (const l of r.lines) el('div', 'result-line', lines, l);
    el('div', `result-stamp stamp-${tone}`, result, r.stamp);
    clearTimeout(stampTimer);
    stampTimer = window.setTimeout(() => playSfx('stamp'), STAMP_SFX_MS);
    cancelAnimationFrame(countRaf);
    if (amount > 0) {
      const t0 = performance.now();
      let lastCoin = 0;
      const tick = (now: number) => {
        const k = Math.min((now - t0) / COUNT_UP_MS, 1);
        big.textContent = `+${money(amount * (1 - (1 - k) ** 3))}`;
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

  const ARRIVED = { fine: S.res_fine, battered: S.res_battered, mess: S.res_mess };
  // The tutorial's receipt adds up to what the wallet got, and nothing else.
  function hiredLines({ fare, tip, hired }: DeliveryResult): string[] {
    if (!hired) return [tx(S.res_hired_again)];
    return [tx(S.res_hired_pay, { pay: money(fare + tip), bonus: money(hired - fare - tip) }), tx(S.res_hired_wallet)];
  }

  function deliveredBanner(r: DeliveryResult) {
    const ftue = cur?.phase === 'ftue';
    const lines = ftue ? hiredLines(r) : [`${tx(S.fare)} ${money(r.fare)} · ${tx(S.res_tip)} ${money(r.tip)}${r.pair ? ` · ${tx(S.res_pair)} ${money(r.pair)}` : ''}`];
    if (r.load && r.arrived) {
      const { soul, left, total, writing } = r.load;
      const reads = writing?.[total - left];
      if (soul === 'eggs') lines.push(tx(S.res_eggs, { n: left, total }));
      else if (reads) lines.push(tx(S.res_cake, { text: tx({ en: reads.en.join(' ').trim(), tr: reads.tr.join(' ').trim() }) }));
      else lines.push(tx(S.res_load, { how: tx(ARRIVED[r.arrived]) }));
    } else if (r.offer.package === 'passenger') {
      lines.push(`${tx(S.res_comfort)} ${pct(Math.round(r.condition))}`);
    }
    if (r.late && r.lateBy > 0) lines.push(tx(S.res_late_by, { t: mmss(r.lateBy) }));
    if (prevPassengerTip !== 0) lines.push(`${tx(S.res_passenger)} ${signed(prevPassengerTip)}`);
    if (!ftue && cur) lines.push(ratingLine(cur.rating));
    // Tone, title and stamp all come from the same facts, so a late delivery never reads as a clean one and the
    // FTUE hire always reads as a win whatever its stars.
    let tone: Tone, title: L10n, stamp: L10n;
    if (ftue) [tone, title, stamp] = ['good', S.hired_title, S.hired_stamp];
    else if (r.late) [tone, title, stamp] = ['late', S.res_late, S.stamp_late];
    else if (r.stars <= 2) [tone, title, stamp] = ['bad', S.res_delivered, S.stamp_meh];
    else [tone, title, stamp] = [r.stars >= 4 ? 'good' : 'info', S.res_delivered, S.stamp_delivered];
    // customerPortrait is being added on the gameplay side; read it optionally until then.
    const face = (r as DeliveryResult & { customerPortrait?: string }).customerPortrait;
    showResult(tone, {
      title: tx(title), amount: ftue ? r.hired || null : r.fare + r.tip + (r.pair ?? 0), stars: r.stars, lines, stamp: tx(stamp),
      portrait: face ? `ui/customers/${face}_${r.stars <= 2 ? 'angry' : 'happy'}.png` : undefined,
    });
  }

  function cancelledBanner(pay: number, fled: boolean) {
    const lines = [tx(fled ? S.res_cancel_fled : S.res_cancel_body)];
    if (cur) lines.push(ratingLine(cur.rating));
    showResult('bad', { title: tx(fled ? S.toast_rider_out : S.toast_cancelled), amount: pay, lines, stamp: tx(fled ? S.stamp_rider_out : S.stamp_cancelled) });
  }

  function hit(points: number) {
    flash.animate([{ opacity: 0.45 }, { opacity: 0 }], { duration: 380, easing: 'ease-out' });
    pulse(healthChip, [{ transform: 'scale(1)' }, { transform: 'scale(1.25)' }, { transform: 'scale(1)' }], 400);
    if (points >= HIT_TOAST_MIN) toast(tx(S.toast_hit, { n: Math.round(points) }), { icon: 'health.svg', kind: 'bad' });
  }

  // ---- events: toasts and one-shot animations ----

  // priority: 0 flavour (money), 1 default, 2 must-read (warnings).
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
    opts: { sub?: string; icon?: string; kind?: 'good' | 'bad' | 'info'; ms?: number; priority?: number; cause?: Cause; stamp?: boolean } = {},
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
    const node = el('div', `toast toast-${opts.kind ?? 'info'}${opts.stamp ? ' toast-stamp' : ''}`, toasts);
    if (opts.stamp) playSfx('stamp', 0.8);
    const ms = opts.ms ?? TOAST_MS;
    node.style.animationDuration = `${ms}ms`;
    if (opts.icon) pic(opts.icon.includes('/') ? opts.icon : ICON + opts.icon, '', 'toast-ico', node); // a picture, or a file of ui/icons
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
    wobble = (loadBox.classList.contains('show') ? loadBox : pkgBox).animate(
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

  // A comic-book sound that jumps out of the drawing, below its box.
  function loadPop(text: string) {
    tipRow.querySelector('.load-pop')?.remove();
    const p = el('span', 'load-pop', tipRow, text);
    p.style.left = `${loadBox.offsetLeft + loadBox.offsetWidth / 2}px`;
    window.setTimeout(() => p.remove(), LOAD_POP_MS);
  }

  function urgentTick(level: 1 | 2) {
    const bg = level === 2 ? '#e8826f' : '#ffd9a0';
    const frames: Keyframe[] = [{ transform: 'scale(1)' }, { transform: 'scale(1.18)', background: bg }, { transform: 'scale(1)' }];
    pulse(tipChip, frames, 500);
    if (pkgBox.classList.contains('show')) pulse(pkgBox, frames, 500);
  }

  // ---- the tip, the safe and why they moved ----
  const TIP_WHY: Record<TipReason, { up: L10n; down: L10n; told?: L10n }> = {
    truth: { up: S.tip_truth, down: S.tip_truth, told: S.tip_truth_told },
    dodge: { up: S.tip_dodge, down: S.tip_dodge, },
    lie: { up: S.tip_lie, down: S.tip_lie, },
    ignored: { up: S.tip_ignored, down: S.tip_ignored, told: S.tip_ignored_told },
    forgiven: { up: S.tip_forgiven, down: S.tip_forgiven },
    load: { up: S.tip_load, down: S.tip_load, told: S.tip_load_told },
    passenger: { up: S.tip_ride_up, down: S.tip_ride_down },
    job: { up: S.tip_job_up, down: S.tip_job_down },
  };
  const told: Partial<Record<TipReason, number>> = recordOf(readJSON<unknown>(TIP_TOLD_KEY, null), isNumber);
  function tell(reason: TipReason) {
    told[reason] = (told[reason] ?? 0) + 1;
    writeJSON(TIP_TOLD_KEY, told);
  }
  let noteTimer = 0;
  let noteReason: TipReason | null = null; // on screen now: the same reason again adds up instead of flickering
  let noteSum = 0;
  let backNow = 0; // ₺ just out of the safe
  let wallNow = false; // the catch about to be told was the painted wall
  let safeHold = 0; // performance.now() until which the safe's figure waits for the coin on its way

  function clearTipNote() {
    clearTimeout(noteTimer);
    noteReason = null;
    tipRow.classList.remove('noted', 'gain', 'loss', 'lied');
  }

  // Where a lie's money went; the first times what to do about it too.
  function lieMoney(caught: boolean, delta: number): string {
    const n = backNow || Math.abs(delta);
    const what = !caught ? (n ? S.lie_fell_cut : S.lie_fell_none) : backNow ? S.lie_caught_back : n ? S.lie_caught_tip : S.lie_caught_none;
    const reason = caught ? 'dodge' : 'lie';
    const explain = n > 0 && (told[reason] ?? 0) < LIE_TOLD_TIMES;
    if (explain) tell(reason);
    return tx(what, { n }) + (explain ? `. ${tx(caught ? S.lie_caught_told : S.lie_fell_told)}` : '');
  }

  function lieEnd(caught: boolean, delta: number, short: boolean, wall: boolean): string {
    if (!short) return tx(caught ? S.lie_caught : S.lie_fell);
    const n = backNow || Math.abs(delta);
    return tx(wall ? S.lie_wall_short : caught ? S.lie_caught_short : S.lie_fell) + (n ? ` ${caught ? '+' : '−'}${money(n)}` : '');
  }

  // `own`: the load's own words for what happened ("3 eggs broke").
  function tipMoved(delta: number, reason: TipReason, own?: L10n) {
    const again = noteReason === reason && !own;
    noteSum = again ? noteSum + delta : delta;
    const good = noteSum > 0 || reason === 'dodge' || reason === 'forgiven';
    clearTipNote();
    noteReason = reason;
    const why = TIP_WHY[reason];
    const intro = root.classList.contains('intro-on'); // it has its own captions
    const lie = !intro && (reason === 'lie' || reason === 'dodge');
    const big = lie || (!intro && reason === 'forgiven'); // a lie's end, whoever paid for it
    const short = viewport.h < SHORT_SCREEN;
    const wall = lie && wallNow;
    wallNow = false;
    noteMain.textContent = lie ? lieEnd(good, delta, short, wall) : tx(own ?? (good ? why.up : why.down)) + (noteSum === 0 ? '' : ` ${signed(noteSum)}`);
    // Each idea is explained once, ever. The intro has its own captions for them.
    // A phone has no room for a second line beside the load: there the first line carries the amount.
    if (short) noteSub.textContent = '';
    else if (wall) noteSub.textContent = tx(S.lie_wall);
    else if (lie) noteSub.textContent = lieMoney(good, delta);
    else if (!again) {
      const explain = why.told && delta !== 0 && !told[reason] && !intro;
      noteSub.textContent = explain ? tx(why.told!) : '';
      if (explain) tell(reason);
    }
    tipRow.classList.add('noted', good ? 'gain' : 'loss');
    tipRow.classList.toggle('lied', big);
    noteTimer = window.setTimeout(clearTipNote, wall ? WALL_NOTE_MS : big ? LIE_NOTE_MS : TIP_NOTE_MS);
    if (good) {
      if (!again) playSfx('coin', 0.35);
      pulse(tipChip, [{ transform: 'scale(1)' }, { transform: 'scale(1.14)' }, { transform: 'scale(1)' }], 450);
    } else {
      pulse(tipChip, [0, -5, 5, -3, 0].map((x) => ({ transform: `translateX(${x}px)` })), 450);
    }
  }

  // A coin crosses from the tip to the safe when she takes her cut, and back when a lie is seen through.
  function runSafe(from: number, to: number) {
    const t0 = performance.now();
    safeHold = t0 + SAFE_COUNT_MS;
    const step = () => {
      const k = Math.min((performance.now() - t0) / SAFE_COUNT_MS, 1);
      setNum(safeText, Math.round(from + (to - from) * k), money);
      if (k < 1) requestAnimationFrame(step);
    };
    step();
  }

  function safeMoved(value: number, delta: number) {
    const into = delta > 0;
    const [from, to] = into ? [tipChip, safeChip] : [safeChip, tipChip];
    const x = (e: HTMLElement) => e.offsetLeft + e.offsetWidth / 2;
    const coin = el('span', 'tip-coin num', tipRow, money(Math.abs(delta)));
    coin.style.left = `${x(from)}px`;
    const dx = x(to) - x(from);
    coin.animate(
      [
        { transform: 'translate(-50%, -50%) scale(0.7)' },
        { transform: `translate(calc(-50% + ${dx / 2}px), -120%) scale(1.15)`, offset: 0.5 },
        { transform: `translate(calc(-50% + ${dx}px), -50%) scale(0.8)` },
      ],
      { duration: COIN_FLY_MS, easing: 'ease-in-out' },
    );
    window.setTimeout(() => coin.remove(), COIN_FLY_MS);
    if (!into) return runSafe(value - delta, value);
    safeHold = performance.now() + COIN_FLY_MS + SAFE_COUNT_MS;
    window.setTimeout(() => {
      playSfx('coin', 0.5);
      runSafe(value - delta, value);
      pulse(safeChip, [{ transform: 'scale(1)' }, { transform: 'scale(1.3)', background: '#f1c4b4' }, { transform: 'scale(1)' }], 500);
    }, COIN_FLY_MS);
  }

  // ---- what the held cards bring: a few lira at a time, so they are told together ----
  const cardMoney = new Map<UpdateDef, number>(); // not told yet
  let cardsToldAt = -Infinity;
  let cardTimer = 0;
  function cardPaid(card: UpdateDef, amount: number) {
    cardMoney.set(card, (cardMoney.get(card) ?? 0) + amount);
    if (performance.now() - cardsToldAt >= CARD_GAP_MS) tellCards();
  }
  // Once this frame's events are through: a delivery pays some cards right after it.
  function tellCards() {
    cardTimer ||= window.setTimeout(() => {
      cardTimer = 0;
      const all = [...cardMoney];
      if (!all.length) return;
      const [[card, amount]] = all;
      cardMoney.clear();
      cardsToldAt = performance.now();
      if (all.length === 1) toast(tx(card.name), { sub: `+${money(amount)}`, icon: cardPic(card.id), kind: 'good', ms: CARD_TOAST_MS });
      else toast(tx(S.toast_cards), { sub: all.map(([c, n]) => `${tx(c.name)} +${money(n)}`).join(' · '), icon: cardPic(card.id), kind: 'good', ms: CARD_TOAST_MS });
    });
  }

  function event(e: NavEvent | ShiftEvent | HudFx) {
    switch (e.type) {
      case 'toast':
        toast(tx(e.text, e.params), { sub: e.sub ? tx(e.sub, e.params) : undefined, icon: e.icon, kind: e.tone, ms: e.ms, stamp: e.stamp, priority: e.stamp ? 2 : undefined });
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
      case 'loadPop':
        loadPop(tx(e.text));
        break;
      case 'urgentTick':
        urgentTick(e.level);
        break;
      case 'penalty':
        toast(tx(S.toast_ped, { n: decimal(e.amount, 2) }), { icon: 'ui/items/pedestrian.webp', kind: 'bad' });
        flash.animate([{ opacity: 0.35 }, { opacity: 0 }], { duration: 380, easing: 'ease-out' });
        break;
      case 'delivered':
        orderOver();
        tellCards();
        // The other parcel is on its way already: one line, no receipt over the road.
        if (e.more) {
          toast(tx(S.toast_first_door, { pay: money(e.result.fare + e.result.tip) }), {
            sub: cur?.order ? tx(S.toast_next_door, { item: tx(cur.order.offer.item.name) }) : undefined, icon: 'cash.svg', kind: 'good', ms: MORE_TOAST_MS, priority: 2,
          });
          playSfx('coin', 0.6);
        } else deliveredBanner(e.result);
        break;
      case 'pickedUp':
        toast(tx(e.ride ? S.toast_boarded : S.toast_picked), { icon: 'pickup.svg', kind: 'good', cause: 'order' });
        break;
      case 'cancelled':
        orderOver();
        if (e.more) toast(`${tx(S.toast_cancelled)}${e.pay > 0 ? ` +${money(e.pay)}` : ''}`, { sub: cur?.order ? tx(S.toast_next_door, { item: tx(cur.order.offer.item.name) }) : undefined, kind: 'bad', ms: MORE_TOAST_MS, priority: 2 });
        else cancelledBanner(e.pay, !!e.fled);
        break;
      case 'target':
        target = e.place;
        break;
      case 'tip':
        tipMoved(e.delta, e.reason, e.why);
        backNow = 0;
        break;
      case 'safe':
        if (e.reason === 'caught') backNow = -e.delta; // the tip event of the same catch follows
        safeMoved(e.value, e.delta);
        break;
      case 'money':
        if (e.reason === 'discovery') toast(tx(S.toast_report, { n: Math.round(e.amount) }), { icon: 'report.svg', kind: 'good', priority: 0 });
        else if (e.reason === 'drift') toast(tx(S.toast_drift_cash, { n: e.amount }), { sub: e.full ? tx(S.toast_style_full) : undefined, icon: 'drift.svg', kind: 'good', priority: 0 });
        else if (e.reason === 'nearMiss') pulse(moneyChip, [{ transform: 'scale(1)' }, { transform: 'scale(1.12)' }, { transform: 'scale(1)' }], 260);
        break; // 'repair': the mechanic prompt shows the spending
      case 'overtime':
        toast(tx(S.toast_overtime, { s: e.seconds }), { sub: e.left ? tx(S.toast_left, { item: tx(e.left) }) : undefined, icon: 'timer.svg', kind: 'info', ms: OVERTIME_TOAST_MS, priority: 2 });
        pulse(clockChip, [{ transform: 'scale(1)' }, { transform: 'scale(1.25)' }, { transform: 'scale(1)' }], 500);
        break;
      case 'cardFelt':
        if (e.amount) cardPaid(e.card, e.amount);
        else toast(tx(e.card.name), { sub: tx(e.card.felt!), icon: cardPic(e.card.id), kind: 'good', ms: CARD_TOAST_MS });
        break;
      case 'wallSpotted':
        wallNow = true;
        break;
      case 'fakeRoadHit':
        flash.animate([{ opacity: 0.55 }, { opacity: 0 }], { duration: 500, easing: 'ease-out' });
        slam(tx(S.stamp_not_road), 'bad', { cause: cur?.order ? 'order' : null });
        break;
      case 'phase':
        if (e.phase === 'shiftEnd' || e.phase === 'continue' || e.phase === 'title' || e.phase === 'free') {
          clearToasts();
          cardMoney.clear(); // the slip has the sums
          clearSlam();
          clearTipNote();
          hideResult();
        } else if (result.classList.contains('docked')) hideResult();
        else if (e.phase === 'board' && result.classList.contains('show')) dockResult();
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
