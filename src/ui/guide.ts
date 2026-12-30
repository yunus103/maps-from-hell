import './guide.css';
import type { NavView, ShiftState } from '../game/types';
import { calmRoad, CHAPTERS, chapterSeen, dueChapters, skipGuide, type GuideChapter } from '../game/guide';
import { tx } from '../game/lang';
import { track } from '../game/telemetry';
import type { Dialog } from './dialog';
import { el, money } from './hud';
import { openSettings, type SettingsTab } from './settingsPanel';
import { S } from './strings';
import { isTouch } from './touch';

const SETTLE_MS = 450; // the screen's own entry animation
const TAP_GUARD_MS = 250; // a double tap doesn't skip a step unread
// Boxes on the road: never right at the start of a drive, one at a time, and only once the road has been calm for a while.
const DRIVE_FIRST_MS = 20000;
const SPACING_MS = 45000;
const CALM_MS = 2000; // at town speed that is also clear of the junction behind
const GAP = 14; // px between the lit part and the card
const PAD = 5;

// The element each step lights (all matches, as one box). `tab`: the settings page it lives on, opened for the step.
// `clear`: what the card may not cover. A step with nothing to light is left out.
const PARTS: Record<string, { sel: string; tab?: SettingsTab; clear?: string }> = {
  phone: { sel: '.hud-phone' },
  arrow: { sel: '.dest-pointer' },
  mood: { sel: '.mood-meter' },
  more: { sel: '.btn-more' },
  furious: { sel: '[data-set="alwaysFurious"]', tab: 'gameplay' },
  swear: { sel: '[data-set="swearFilter"]', tab: 'gameplay' },
  clip: { sel: '[data-set="clip"]', tab: 'graphics' },
  update: { sel: '.news' },
  tip: { sel: '.chip-tip' },
  safe: { sel: '.chip-safe' },
  load: { sel: '.load-box' },
  condition: { sel: '.st-rating, .st-health' },
  week: { sel: '.end-main .wk', clear: '.rt-claim' },
  garage: { sel: '.end-btns .btn-garage', clear: '.rt-claim' },
};

export interface RoadNow {
  nav: NavView;
  speed: number; // m/s
  yawRate: number; // rad/s
  talking: boolean; // YOLDAŞ or someone else has a line up
}

export interface Guide {
  // Every frame. `free`: nothing else (a cutscene, a loading cover) has the screen. True: the drive stands still.
  update(s: ShiftState, free: boolean, road: () => RoadNow): boolean;
}

export function createGuide(root: HTMLElement, hold: (on: boolean) => void): Guide {
  const layer = el('div', 'guide', root);
  layer.hidden = true;
  const ring = el('div', 'guide-ring', layer);
  const card = el('div', 'guide-card', layer);
  card.setAttribute('role', 'dialog');
  card.setAttribute('aria-live', 'polite');

  let chapter: GuideChapter | null = null;
  let step = 0;
  let dueAt = 0; // when the waiting chapter's first part came up
  let shownAt = 0;
  let shown = false;
  let held = false;
  let settings: Dialog | null = null;
  let placed = '';
  let sized = ''; // the layer when the lit part was last scrolled to: a turned phone has it elsewhere
  let params: Record<string, string | number> = {};
  let phase = '';
  let quietUntil = 0; // no box on the road before this
  let calmSince = 0;

  function box(id: string): DOMRect | null {
    let l = Infinity, t = Infinity, r = -Infinity, b = -Infinity;
    for (const e of root.querySelectorAll<HTMLElement>(PARTS[id].sel)) {
      const c = e.getBoundingClientRect();
      if (!c.width || !e.checkVisibility({ opacityProperty: true, visibilityProperty: true })) continue;
      l = Math.min(l, c.left); t = Math.min(t, c.top); r = Math.max(r, c.right); b = Math.max(b, c.bottom);
    }
    return r > l ? new DOMRect(l, t, r - l, b - t) : null;
  }

  function setHold(on: boolean) {
    if (on === held) return;
    held = on;
    hold(on);
  }

  function openTab(tab: SettingsTab | undefined) {
    settings?.close();
    settings = tab ? openSettings(root.querySelector<HTMLElement>('.scr-home') ?? root, null, tab) : null;
  }

  // The first step from `i` on whose part is on the screen.
  function show(i: number) {
    const { steps } = chapter!;
    for (; i < steps.length; i++) {
      const part = PARTS[steps[i].id];
      openTab(part.tab);
      if (box(steps[i].id)) break;
    }
    if (i >= steps.length) return finish(false);
    step = i;
    shownAt = performance.now();
    const s = steps[i];
    card.textContent = '';
    if (steps.length > 1) el('div', 'guide-count num', card, `${i + 1}/${steps.length}`);
    el('h3', 'guide-title', card, tx(s.title));
    el('p', 'guide-text', card, tx(isTouch() && s.touchText ? s.touchText : s.text, params));
    const row = el('div', 'guide-btns', card);
    const skip = el('button', 'guide-skip', row, tx(S.guide_skip));
    skip.type = 'button';
    skip.onclick = (e) => {
      e.stopPropagation();
      finish(true);
    };
    // The lit part's own button is the orange one (the update's "Mecbur, tamam").
    const next = el('button', `btn ${root.querySelector(PARTS[s.id].sel)?.querySelector('.btn-primary') ? 'btn-secondary' : 'btn-primary'} guide-next`, row);
    next.type = 'button';
    el('span', 'btn-label', next, tx(S.guide_next));
    placed = sized = '';
    place();
    if (!shown) {
      shown = true;
      layer.hidden = false;
    }
  }

  function finish(skipped: boolean) {
    openTab(undefined);
    if (skipped) skipGuide();
    else chapterSeen(chapter!.id);
    track('guide', { chapter: chapter!.id, step: chapter!.steps[Math.min(step, chapter!.steps.length - 1)].id, skipped });
    if (chapter!.moment) quietUntil = performance.now() + SPACING_MS;
    chapter = null;
    dueAt = 0;
    shown = false;
    layer.hidden = true;
    setHold(false);
  }

  const next = () => {
    if (performance.now() - shownAt > TAP_GUARD_MS) show(step + 1);
  };

  // The card goes to the side of the lit part with the most room; where none has enough it lies flat, buttons beside the text.
  function place() {
    const area = layer.getBoundingClientRect();
    const { id } = chapter!.steps[step];
    const size = `${area.width | 0},${area.height | 0}`;
    if (size !== sized) {
      sized = size;
      root.querySelector(PARTS[id].sel)?.scrollIntoView({ block: 'nearest' });
    }
    const r = box(id);
    const key = r ? `${r.left | 0},${r.top | 0},${r.width | 0},${r.height | 0},${size}` : size;
    if (key === placed) return;
    placed = key;
    card.classList.remove('flat');
    let w = card.offsetWidth, h = card.offsetHeight;
    ring.hidden = !r;
    layer.classList.toggle('no-ring', !r);
    let x = (area.width - w) / 2;
    let y = (area.height - h) / 2;
    if (r) {
      const l = r.left - area.left - PAD, t = r.top - area.top - PAD, rw = r.width + 2 * PAD, rh = r.height + 2 * PAD;
      ring.style.cssText = `left:${l}px;top:${t}px;width:${rw}px;height:${rh}px`;
      const { clear } = PARTS[id];
      const keep = clear && root.querySelector(clear)?.getBoundingClientRect();
      const covers = (x: number, y: number) => {
        if (!keep) return false;
        const [left, top] = [area.left + Math.max(GAP, Math.min(x, area.width - w - GAP)), area.top + Math.max(GAP, Math.min(y, area.height - h - GAP))];
        return left < keep.right && left + w > keep.left && top < keep.bottom && top + h > keep.top;
      };
      const best = () => [
        { free: area.width - l - rw - w, x: l + rw + GAP, y: t + (rh - h) / 2 },
        { free: l - w, x: l - GAP - w, y: t + (rh - h) / 2 },
        { free: area.height - t - rh - h, x: l + (rw - w) / 2, y: t + rh + GAP },
        { free: t - h, x: l + (rw - w) / 2, y: t - GAP - h },
      ].sort((a, b) => Number(covers(a.x, a.y)) - Number(covers(b.x, b.y)) || b.free - a.free)[0];
      let room = best();
      if (room.free < GAP) {
        card.classList.add('flat');
        w = card.offsetWidth;
        h = card.offsetHeight;
        room = best();
      }
      ({ x, y } = room);
    }
    const m = GAP;
    card.style.left = `${Math.max(m, Math.min(x, area.width - w - m))}px`;
    card.style.top = `${Math.max(m, Math.min(y, area.height - h - m))}px`;
  }

  layer.onclick = next;
  // Registered at start-up, before any dialog's own handler: while a step is up no other key reaches the game.
  const onKey = (e: KeyboardEvent) => {
    if (!shown) return;
    e.stopImmediatePropagation();
    if (e.type === 'keydown' && !e.repeat) {
      if (e.key === 'Escape') finish(true);
      else if (e.key === 'Enter' || e.key === ' ' || e.key === 'ArrowRight') next();
    }
    if (e.key !== 'F5' && e.key !== 'F12') e.preventDefault();
  };
  addEventListener('keydown', onKey, true);
  addEventListener('keyup', onKey, true);

  // Whoever comes back to an unfinished shift wants its button, not a tour of the title.
  const welcomeBack = (c: GuideChapter): boolean => c.phases.includes('title') && root.querySelector('.scr-home .btn-resume') !== null;

  // Whether the car may be stopped now for a chapter that waited for its moment.
  function calm(road: () => RoadNow, now: number): boolean {
    if (now < quietUntil) return false;
    const { nav, speed, yawRate, talking } = road();
    if (talking || !calmRoad(nav, speed, yawRate)) calmSince = 0;
    else calmSince ||= now;
    return calmSince > 0 && now - calmSince > CALM_MS;
  }

  return {
    update(s, free, road) {
      const now = performance.now();
      if (s.phase !== phase) {
        if (phase !== 'paused' && s.phase === 'driving') quietUntil = Math.max(quietUntil, now + DRIVE_FIRST_MS);
        phase = s.phase;
      }
      if (chapter && shown) {
        if (free && chapter.phases.includes(s.phase)) place();
        else { // paused under it, or turned upright: the chapter starts over when its screen is back
          openTab(undefined);
          chapter = null;
          dueAt = 0;
          shown = false;
          layer.hidden = true;
          setHold(false);
        }
        return held;
      }
      const all = dueChapters(s, () => road().nav);
      const due = free ? all.find((c) => (c.moment ? calm(road, now) && box(c.steps[0].id) : !welcomeBack(c))) : undefined;
      if (due !== chapter) {
        chapter = due ?? null;
        dueAt = 0;
      }
      if (!chapter || (!dueAt && !box(chapter.steps[0].id))) {
        setHold(false);
        return false;
      }
      dueAt ||= now;
      setHold(s.phase === 'ftue' || s.phase === 'driving');
      if (chapter.moment || now - dueAt >= SETTLE_MS) {
        const w = s.summary?.week?.view;
        params = w ? { n: w.shifts, pay: money(w.target) } : {};
        show(0);
      }
      return held;
    },
  };
}

if (import.meta.env.DEV) for (const c of CHAPTERS) for (const s of c.steps) if (!PARTS[s.id]) console.error(`guide: no element for ${s.id}`);
