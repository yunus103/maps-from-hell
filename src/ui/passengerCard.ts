import './passenger.css';
import type { GamePhase, L10n, PassengerId, PassengerView, Turn } from '../game/types';
import { getLang, tx } from '../game/lang';
import { PASSENGERS } from '../game/passengers';
import { ANGRY_AT, WARN_AT } from '../game/patience';
import { el, money, pic } from './hud';

const ICON = 'ui/icons/';
const S = {
  waiting: { en: 'Waiting at pickup', tr: 'Alım noktasında bekliyor' } as L10n,
};
type Want = PassengerView['wants'];
const WANT_SRC: Partial<Record<Turn, string>> = { left: 'turn_left.svg', right: 'turn_right.svg', straight: 'straight.svg' };
const WANT_FB: Partial<Record<Turn, string>> = { left: '↰', right: '↱', straight: '↑' };
const HAPPY = 0.8;
const MOOD_DROP_SHAKE = 0.08; // a mood fall this big in one frame (a crash) shakes the portrait

// The faces change where the passenger speaks up (game/patience.ts): warned, then angry.
const WARNED = WARN_AT / 100;
const ANGRY = ANGRY_AT / 100;
function moodFace(m: number): string {
  return m >= HAPPY ? '😄' : m > WARNED ? '🙂' : m > ANGRY ? '😐' : m > 0.12 ? '😠' : '🤬';
}

type Portrait = 'happy' | 'neutral' | 'annoyed';
const portraitFor = (m: number): Portrait => (m > WARNED ? 'happy' : m > ANGRY ? 'neutral' : 'annoyed');

// Restart a one-shot CSS animation class. Re-added a frame later (this runs inside the render loop's frame), so the
// removal gets styled in between without forcing a layout mid-frame.
function kick(e: HTMLElement, cls: string) {
  e.classList.remove(cls);
  requestAnimationFrame(() => e.classList.add(cls));
}

export function createPassengerCard(root: HTMLElement): { update(v: PassengerView | null, phase: GamePhase): void } {
  const card = el('div', 'pcard', root);
  const wait = el('div', 'pcard-wait', root);
  const waitIco = el('span', 'pcard-wait-ico', wait);
  const waitText = el('span', 'pcard-wait-text', wait);

  const top = el('div', 'pcard-top', card);
  const faceBox = el('div', 'pcard-face-box', top);
  const info = el('div', 'pcard-info', top);
  const name = el('div', 'pcard-name', info);
  const tag = el('div', 'pcard-tag', info);
  const row = el('div', 'pcard-row', card);
  const moodIco = el('span', 'pcard-mood-ico', row);
  const moodBar = el('div', 'pcard-mood', row);
  const moodFill = el('div', 'pcard-mood-fill', moodBar);
  const tipText = el('span', 'pcard-tip num', row);
  const bubble = el('div', 'pcard-bubble', card);
  const wantImg = el('img', 'pcard-want', bubble);
  wantImg.alt = '';
  wantImg.onerror = () => wantImg.classList.add('missing');
  const wantFb = el('span', 'pcard-want-fb', bubble);

  let id: PassengerId | null = null;
  let lang = getLang();
  let shown = false;
  let waiting = false;
  let mood = -1;
  let face01 = '';
  let portrait: Portrait | null = null;

  // pic() swaps a missing portrait for an emoji span, so clear the whole box, not just the last <img>.
  function setPortrait(pid: PassengerId, p: Portrait) {
    portrait = p;
    faceBox.replaceChildren();
    if (pid === 'sleeper') el('span', 'pcard-face fb', faceBox, p === 'annoyed' ? '😠' : PASSENGERS[pid].emoji); // no portraits yet
    else pic(`ui/passengers/${pid}_${p}.png`, PASSENGERS[pid].emoji, 'pcard-face', faceBox);
  }
  addEventListener('resize', () => (id = null)); // built again: the full name may fit now, or not any more
  let tip = NaN;
  let want: Want = null;
  let note: PassengerView['note'] = null;

  function setShown(s: boolean) {
    if (s !== shown) card.classList.toggle('show', (shown = s));
  }
  function setWaiting(w: boolean) {
    if (w !== waiting) wait.classList.toggle('show', (waiting = w));
  }

  function build(v: PassengerView) {
    id = v.id;
    lang = getLang();
    const def = PASSENGERS[v.id];
    setPortrait(v.id, portraitFor(v.mood));
    faceBox.style.setProperty('--tint', `#${def.color.toString(16).padStart(6, '0')}`);
    name.textContent = tx(def.name);
    if (name.scrollWidth > name.clientWidth) name.textContent = def.short;
    tag.textContent = tx(def.tagline);
    waitIco.textContent = def.emoji;
    waitText.textContent = tx(S.waiting);
    mood = -1;
    tip = NaN;
    want = null;
    note = null;
    tag.className = 'pcard-tag';
    bubble.classList.remove('show');
  }

  return {
    update(v, phase) {
      const on = phase === 'driving' && v !== null;
      setShown(on && v.aboard);
      setWaiting(on && !v.aboard);
      if (!on) return;
      if (v.id !== id || getLang() !== lang) build(v);

      if (v.mood !== mood) {
        if (mood >= 0 && mood - v.mood > MOOD_DROP_SHAKE) kick(faceBox, 'shake');
        mood = v.mood;
        moodFill.style.setProperty('--v', mood.toFixed(3));
        const p = portraitFor(mood);
        if (p !== portrait) setPortrait(v.id, p);
      }
      const f = v.asleep ? '💤' : moodFace(mood);
      if (f !== face01) moodIco.textContent = face01 = f;
      // Why their patience fell takes the tagline's place for a moment: the player always knows, and nothing new opens.
      if (v.note !== note) {
        note = v.note;
        tag.textContent = tx(note ? note.text : PASSENGERS[v.id].tagline);
        tag.className = `pcard-tag${note ? ` ${note.tone}` : ''}`;
      }
      if (v.tipDelta !== tip) {
        if (!Number.isNaN(tip)) kick(faceBox, v.tipDelta > tip ? 'bounce' : 'shake');
        tip = v.tipDelta;
        tipText.textContent = tip === 0 ? money(0) : `${tip > 0 ? '+' : '−'}${money(Math.abs(tip))}`;
        tipText.classList.toggle('up', tip > 0);
        tipText.classList.toggle('down', tip < 0);
      }
      if (v.wants !== want) {
        want = v.wants;
        bubble.classList.toggle('show', want !== null);
        if (want) {
          const photo = want === 'photo';
          wantImg.classList.toggle('missing', photo);
          if (!photo) wantImg.src = ICON + (WANT_SRC[want as Turn] ?? 'straight.svg');
          wantFb.textContent = photo ? '📸' : WANT_FB[want as Turn] ?? '↑';
          kick(bubble, 'pop');
        }
      }
    },
  };
}
