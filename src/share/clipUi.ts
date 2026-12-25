import { onLangChange, tx } from '../game/lang';
import { shared } from '../game/telemetry';
import { el } from '../ui/hud';
import { onSettingsChange } from '../settings';
import { S } from '../ui/strings';
import { isTouch } from '../ui/touch';
import type { createClipRecorder } from './clip';

const OFFER_MS = 4000;
const NOTE_MS = 1800;
const CLIP_ICON = '<svg viewBox="0 0 24 24"><rect x="3" y="6" width="13" height="12" rx="2" /><path d="m16 10 5-3v10l-5-3" /></svg>';

// Corner button + K key to save the rolling clip, and a short "Save clip?" pill after a highlight moment.
export function createClipUi(corner: HTMLElement, clip: ReturnType<typeof createClipRecorder>, canSave: () => boolean) {
  const btn = el('button', 'cbtn cbtn-clip', corner);
  btn.type = 'button';
  btn.innerHTML = CLIP_ICON;
  const pill = el('button', 'clip-pill', corner.parentElement ?? corner);
  pill.type = 'button';
  let hideTimer = 0;
  const relabel = () => btn.setAttribute('aria-label', tx(S.clip));
  relabel();
  onLangChange(relabel);
  const sync = () => (btn.hidden = !clip.supported || !clip.allowed());
  sync();
  onSettingsChange(sync);

  function note(text: string, ms: number, offer: boolean) {
    pill.textContent = text;
    pill.classList.add('show');
    pill.classList.toggle('offer', offer);
    clearTimeout(hideTimer);
    hideTimer = window.setTimeout(() => pill.classList.remove('show', 'offer'), ms);
  }

  async function save() {
    if (!clip.enabled || !canSave()) return;
    pill.classList.remove('show');
    const r = await clip.save();
    if (r) shared('clip', r);
    if (r === null) note(tx(S.clip_wait), NOTE_MS, false);
    else if (r === 'saved') note(tx(S.clip_saved), NOTE_MS, false);
  }

  btn.onclick = () => void save();
  pill.onclick = () => void save();
  addEventListener('keydown', (e) => {
    if (e.code === 'KeyK' && !e.repeat) void save();
  });

  return {
    // A highlight just happened (fake-road reveal, package smash).
    offer() {
      if (clip.enabled && canSave()) note(`🎬 ${tx(S.clip_offer)}${isTouch() ? '' : ' (K)'}`, OFFER_MS, true);
    },
  };
}
