import './touch.css';
import type { L10n } from '../game/types';
import { onLangChange, tx } from '../game/lang';
import { queueReset, touchInput } from '../input';
import { S } from './strings';
import { el } from './hud';
import { enterFullscreen, fullscreenSupported } from './fullscreen';
import { SPEAKER, SS } from './settingsPanel';
import { hostApp } from '../net/device';
import { onSettingsChange, saveSettings, settings, type ControlSize } from '../settings';
import { onViewportChange } from './viewport';

// Hand-drawn control icons: cream strokes with round caps, like the corner icons.
const CHEV_LEFT = '<svg viewBox="0 0 24 24"><path d="M14.5 5 7.5 12l7 7" /></svg>';
const CHEV_RIGHT = '<svg viewBox="0 0 24 24"><path d="m9.5 5 7 7-7 7" /></svg>';
// tall pedal: a push-up chevron over grip ridges
const GAS = '<svg viewBox="0 0 24 36"><path d="m7 12 5-5 5 5M7 18.5h10M7 23.5h10M7 28.5h10" /></svg>';
// wide pedal: grip ridges only
const BRAKE = '<svg viewBox="0 0 36 24"><path d="M9 7.5h18M8 12h20M9 16.5h18" /></svg>';
// a pulled lever on its base plate
const HANDBRAKE = '<svg viewBox="0 0 24 24"><path d="M4.5 19.5h15M9 19.5l6.5-12.5M13.2 5.8l4.6 2.4" /></svg>';
// a bulb horn: squeeze ball, tube, bell (a speaker outline read as "mute")
export const HORN = '<svg viewBox="0 0 24 24"><circle cx="6" cy="12" r="3.3" /><path d="M9.3 12h4M13.3 12 20 7.2v9.6z" /></svg>';
const PAUSE = '<svg viewBox="0 0 24 24"><path d="M8 5v14M16 5v14" /></svg>';
const RESET = '<svg viewBox="0 0 24 24"><path d="M4 12a8 8 0 1 0 2.4-5.7M4 4v4.5h4.5" /></svg>';

const SIZE_SCALE: Record<ControlSize, number> = { small: 0.85, medium: 1, large: 1.15 };

const root = document.documentElement;
export const isTouch = () => root.classList.contains('is-touch');

// Touch UI turns on for coarse pointers, or on the first real touch (touch laptops report a fine primary pointer).
// ?mobile forces it for desktop testing.
if (matchMedia('(pointer: coarse)').matches || new URLSearchParams(location.search).has('mobile')) root.classList.add('is-touch');
addEventListener('touchstart', () => root.classList.add('is-touch'), { once: true, passive: true });
// Long-press would open the context menu / text callout over a held button.
addEventListener('contextmenu', (e) => {
  if (isTouch()) e.preventDefault();
});
// iOS ignores user-scalable=no: gesturestart (WebKit only) is the pinch, dblclick the double-tap zoom.
document.addEventListener('gesturestart', (e) => e.preventDefault());
document.addEventListener('dblclick', (e) => e.preventDefault());

const portrait = matchMedia('(orientation: portrait)');

// A drive that can't go on upright: the rotate card stays up (over the pause screen) until the phone turns back.
// True when the hold was set, so a caller (resume in portrait) knows not to start driving.
export function holdForRotate(): boolean {
  if (!isTouch() || !portrait.matches) return false;
  root.classList.add('rotate-hold');
  return true;
}
portrait.addEventListener('change', () => {
  if (!portrait.matches) root.classList.remove('rotate-hold');
});

export function createTouchControls(ui: HTMLElement, pause: () => void, horn: (down: boolean) => void) {
  const pad = el('div', 'touch', ui);
  // Pedals and steering run on pointer events only; cancelling touchend drops the synthetic click, and with it the
  // double-tap zoom iOS still applies to a fast second tap on the gas.
  pad.addEventListener('touchend', (e) => e.preventDefault(), { passive: false });
  const corner = el('div', 'corner', ui);
  const releases: (() => void)[] = [];
  // Per-pointer lifts: a finger that ends anywhere (off the button, captured or not) lets go of what it held.
  const lifts: ((id: number) => void)[] = [];
  const lift = (e: PointerEvent) => lifts.forEach((f) => f(e.pointerId));
  addEventListener('pointerup', lift, true);
  addEventListener('pointercancel', lift, true);
  let shown: boolean | null = null;
  const labelled: [HTMLElement, L10n][] = [];
  const label = (e: HTMLElement, text: L10n) => {
    labelled.push([e, text]);
    e.setAttribute('aria-label', tx(text));
  };
  onLangChange(() => labelled.forEach(([e, text]) => e.setAttribute('aria-label', tx(text))));

  // Quick mute (every channel); M on the keyboard. Touch hides it while driving: it waits on the pause screen.
  const mute = el('button', 'cbtn cbtn-mute', corner);
  mute.type = 'button';
  mute.innerHTML = SPEAKER;
  const toggleMute = () => {
    settings.muteAll = !settings.muteAll;
    saveSettings();
  };
  const syncMute = () => {
    mute.setAttribute('aria-pressed', String(settings.muteAll));
    mute.setAttribute('aria-label', `${tx(SS.mute)} (M)`);
    mute.title = `${tx(SS.mute)} (M)`;
  };
  mute.onclick = toggleMute;
  addEventListener('keydown', (e) => {
    if (e.code === 'KeyM' && !e.repeat && !e.ctrlKey && !e.metaKey && !e.altKey) toggleMute();
  });
  syncMute();
  onSettingsChange(syncMute);
  onLangChange(syncMute);

  // A held control: down while any finger is on it, tracked per pointer so a second finger lifting off doesn't
  // release what the first still holds.
  function hold(parent: HTMLElement, cls: string, text: L10n, svg: string, onChange: (down: boolean) => void) {
    const b = el('div', `tbtn ${cls}`, parent);
    b.setAttribute('role', 'button');
    b.innerHTML = svg;
    label(b, text);
    const ids = new Set<number>();
    let down = false;
    const sync = () => {
      if (ids.size > 0 === down) return;
      down = ids.size > 0;
      b.classList.toggle('on', down);
      onChange(down);
    };
    b.addEventListener('pointerdown', (e) => {
      e.preventDefault();
      if (!shown) return; // hidden (paused, menus): a press must not arm a pedal for the next drive
      try {
        b.setPointerCapture(e.pointerId);
      } catch {
        // Synthetic or already-ended pointers can't be captured; the press still counts.
      }
      ids.add(e.pointerId);
      sync();
    });
    const up = (e: PointerEvent) => {
      ids.delete(e.pointerId);
      sync();
    };
    b.addEventListener('pointerup', up);
    b.addEventListener('pointercancel', up);
    b.addEventListener('lostpointercapture', up);
    releases.push(() => {
      ids.clear();
      sync();
    });
    lifts.push((id) => {
      if (ids.delete(id)) sync();
    });
  }

  function tap(cls: string, text: L10n, svg: string, onTap: () => void) {
    const b = el('button', `cbtn ctl-touch ${cls}`, corner);
    b.type = 'button';
    b.innerHTML = svg;
    label(b, text);
    b.onclick = onTap;
    return b;
  }

  // Left thumb: one pill, one hit zone. The side comes from x vs the pill's centre, re-read on every move, so the
  // thumb can rock left/right without lifting. The centre is cached: read on the first press after a show, a
  // resize, a rotation or a control-size change, never per move.
  const steer = el('div', 'touch-steer', pad);
  const left = el('div', 'steer-half steer-l', steer);
  left.innerHTML = CHEV_LEFT;
  label(left, S.touch_steer_left);
  const right = el('div', 'steer-half steer-r', steer);
  right.innerHTML = CHEV_RIGHT;
  label(right, S.touch_steer_right);
  let zone: { cx: number; dead: number } | null = null;
  const forgetZone = () => (zone = null);
  onViewportChange(forgetZone);

  const presses = new Map<number, number>(); // pointer → side
  let steerL = false;
  let steerR = false;
  const syncSteer = () => {
    let l = false;
    let r = false;
    for (const side of presses.values()) {
      if (side < 0) l = true;
      else if (side > 0) r = true;
    }
    touchInput.left = l;
    touchInput.right = r;
    if (l !== steerL) left.classList.toggle('on', (steerL = l));
    if (r !== steerR) right.classList.toggle('on', (steerR = r));
  };
  const readSteer = (e: PointerEvent) => {
    if (!zone) {
      const r = steer.getBoundingClientRect();
      zone = { cx: r.left + r.width / 2, dead: r.width * 0.06 };
    }
    const dx = e.clientX - zone.cx;
    presses.set(e.pointerId, Math.abs(dx) < zone.dead ? 0 : Math.sign(dx));
    syncSteer();
  };
  steer.addEventListener('pointerdown', (e) => {
    e.preventDefault();
    if (!shown) return;
    try {
      steer.setPointerCapture(e.pointerId);
    } catch {
      // Synthetic or already-ended pointers can't be captured; the press still counts.
    }
    readSteer(e);
  });
  steer.addEventListener('pointermove', (e) => {
    if (presses.has(e.pointerId)) readSteer(e);
  });
  const liftSteer = (e: PointerEvent) => {
    presses.delete(e.pointerId);
    syncSteer();
  };
  steer.addEventListener('pointerup', liftSteer);
  steer.addEventListener('pointercancel', liftSteer);
  steer.addEventListener('lostpointercapture', liftSteer);
  releases.push(() => {
    presses.clear();
    syncSteer();
  });
  lifts.push((id) => {
    if (presses.delete(id)) syncSteer();
  });

  // Right thumb, in an arc around where it rests: gas on the edge, brake inside it, handbrake up the arc, horn on top.
  const pedals = el('div', 'touch-pedals', pad);
  hold(pedals, 'tbtn-gas', S.touch_gas, GAS, (d) => (touchInput.gas = d));
  hold(pedals, 'tbtn-brake', S.touch_brake, BRAKE, (d) => (touchInput.brake = d));
  hold(pedals, 'tbtn-hand', S.touch_handbrake, HANDBRAKE, (d) => (touchInput.handbrake = d));
  hold(pedals, 'tbtn-horn', S.touch_horn, HORN, horn);

  const resetBtn = tap('cbtn-reset', S.touch_reset, RESET, queueReset);
  let resetHinted = false;
  // The car lies flipped (car.isFlipped): the reset button pulses in orange until it's back on its wheels.
  function setResetHint(on: boolean) {
    if (on === resetHinted) return;
    resetHinted = on;
    resetBtn.classList.toggle('hint', on);
  }
  tap('cbtn-pause', S.touch_pause, PAUSE, pause);

  // Control size setting → --tb-scale on #ui; written only when it changes.
  let scale = 0;
  const syncSize = () => {
    const s = SIZE_SCALE[settings.controlSize] ?? 1;
    if (s === scale) return;
    scale = s;
    ui.style.setProperty('--tb-scale', String(s));
    zone = null;
  };
  syncSize();
  onSettingsChange(syncSize);

  const releaseAll = () => releases.forEach((r) => r());
  addEventListener('blur', releaseAll);
  document.addEventListener('visibilitychange', releaseAll);

  // Called every frame with "simulating"; html.is-driving gates the rotate card and the driving corner.
  function setVisible(v: boolean) {
    if (v === shown) return;
    shown = v;
    pad.classList.toggle('show', v);
    corner.classList.toggle('drive', v);
    root.classList.toggle('is-driving', v);
    // Both ways: nothing held before a pause or a menu carries into the next drive.
    releaseAll();
    if (v) zone = null;
  }

  const rotate = el('div', 'rotate', ui);
  el('div', 'rotate-ico', rotate, '⟳');
  const rotTitle = el('div', 'rotate-title', rotate);
  const rotBody = el('div', 'rotate-body', rotate);
  // Android: fullscreen also locks landscape, the quickest way out for a phone with rotation lock on.
  const rotTap = fullscreenSupported ? el('div', 'rotate-tap', rotate) : null;
  if (rotTap) rotate.addEventListener('click', enterFullscreen);
  // An app's built-in browser may never turn: the way out is a real browser.
  const app = hostApp();
  const rotApp = app ? el('div', 'rotate-body', rotate) : null;
  const rotCopy = app ? el('button', 'btn btn-primary rotate-copy', rotate) : null;
  if (rotCopy) {
    rotCopy.type = 'button';
    rotCopy.onclick = async (e) => {
      e.stopPropagation(); // the card itself is the fullscreen button
      const ok = await navigator.clipboard?.writeText(`${location.origin}/?utm_source=${app}`).then(() => true, () => false);
      rotCopy.textContent = ok ? tx(S.copied) : location.host; // these browsers often refuse: show what to type
    };
  }
  const relabelRotate = () => {
    rotTitle.textContent = tx(S.rotate_title);
    rotBody.textContent = tx(S.rotate_body);
    if (rotApp) rotApp.textContent = tx(S.rotate_app);
    if (rotCopy) rotCopy.textContent = tx(S.copy_link);
    if (rotTap) rotTap.textContent = tx(S.rotate_tap);
  };
  relabelRotate();
  onLangChange(relabelRotate);

  // main asks once per frame, before it pauses an upright drive: while driving, that pause also holds the rotate card.
  function isPortrait() {
    const p = portrait.matches && isTouch();
    if (p && shown) holdForRotate();
    return p;
  }

  return { corner, setVisible, setResetHint, isPortrait };
}
