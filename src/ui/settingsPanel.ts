import './settings.css';
import type { L10n } from '../game/types';
import { tx } from '../game/lang';
import { RADIO_NAMES, stepRadio } from '../audio';
import { onSettingsChange, saveSettings, settings, type Channel, type ControlSize } from '../settings';
import { el } from './hud';
import { S } from './strings';
import { applyDraft, buildGraphicsOptions, currentDraft, GO } from './graphicsOptions';
import { TIER } from '../quality';

// Copy for the settings card, the HUD radio and the mute button.
export const SS = {
  settings: { en: 'Settings', tr: 'Ayarlar' },
  music: { en: 'Music', tr: 'Müzik' },
  sfx: { en: 'Sound effects', tr: 'Efektler' },
  voice: { en: 'YOLDAŞ voice', tr: 'YOLDAŞ sesi' },
  radio: { en: 'Radio', tr: 'Radyo' },
  mute: { en: 'Mute', tr: 'Sessiz' },
  esp: { en: 'ESP grip assist', tr: 'ESP yol tutuş desteği' },
  esp_on: { en: 'Less sliding: drifts only with the handbrake, drift points ×0.5.', tr: 'Daha az kayma: drift sadece el freniyle, drift puanı ×0,5.' },
  esp_off: { en: 'Full slide physics: power-over drifts, full drift points.', tr: 'Tam kayma fiziği: gazla drift, tam drift puanı.' },
  swear: { en: 'Swear filter', tr: 'Küfür filtresi' },
  swear_on: { en: 'Swearing is bleeped and masked in subtitles.', tr: 'Küfürler bip\'leniyor, altyazıda gizleniyor.' },
  swear_off: { en: 'Everyone swears freely. Uncensored.', tr: 'Herkes ağzına geleni söylüyor. Sansürsüz.' },
  on: { en: 'ON', tr: 'AÇIK' },
  off: { en: 'OFF', tr: 'KAPALI' },
  prev: { en: 'Previous station', tr: 'Önceki istasyon' },
  next: { en: 'Next station', tr: 'Sonraki istasyon' },
} satisfies Record<string, L10n>;

export const SPEAKER = '<svg viewBox="0 0 24 24"><path d="M4 9.5h3.5L12 5.5v13l-4.5-4H4z" /><path class="spk-wave" d="M15.5 9a4 4 0 0 1 0 6M18 6.5a7.5 7.5 0 0 1 0 11" /><path class="spk-x" d="m16 9.5 5 5m0-5-5 5" /></svg>';

// The open card's refresh (the B/N/M keys change settings while it is up); one subscription for every card built.
let refresh = () => {};
onSettingsChange(() => refresh());

function volumeRow(parent: HTMLElement, ch: Channel, label: L10n) {
  const row = el('div', 'set-row', parent);
  el('span', 'set-label', row, tx(label));
  const slider = el('input', 'set-slider', row);
  slider.type = 'range';
  slider.min = '0';
  slider.max = '1';
  slider.step = '0.05';
  slider.setAttribute('aria-label', tx(label));
  const mute = el('button', 'set-mute', row);
  mute.type = 'button';
  mute.innerHTML = SPEAKER;
  mute.setAttribute('aria-label', `${tx(SS.mute)}: ${tx(label)}`);
  const sync = () => {
    slider.value = String(settings[ch]);
    slider.style.setProperty('--v', String(settings[ch]));
    mute.setAttribute('aria-pressed', String(settings.mute[ch]));
    row.classList.toggle('muted', settings.mute[ch]);
  };
  slider.oninput = () => {
    settings[ch] = Number(slider.value);
    // Dragging a slider up means "I want to hear this".
    if (settings[ch] > 0) settings.mute[ch] = false;
    saveSettings();
  };
  mute.onclick = () => {
    settings.mute[ch] = !settings.mute[ch];
    saveSettings();
  };
  sync();
  return sync;
}

const CONTROL_SIZES: [ControlSize, L10n][] = [['small', S.control_small], ['medium', S.control_medium], ['large', S.control_large]];

// Touch pedal/steering size (touch.ts scales --tb); CSS hides the group without touch. Applies at once.
function controlSizeGroup(parent: HTMLElement) {
  const box = el('div', 'go-group go-compact set-ctl', parent);
  el('div', 'go-label', box, tx(S.control_size));
  const row = el('div', 'go-opts', box);
  row.setAttribute('role', 'radiogroup');
  row.setAttribute('aria-label', tx(S.control_size));
  const btns = CONTROL_SIZES.map(([size, label]) => {
    const b = el('button', 'go-opt', row);
    b.type = 'button';
    b.setAttribute('role', 'radio');
    el('span', 'go-opt-name', b, tx(label));
    b.onclick = () => {
      settings.controlSize = size;
      saveSettings();
    };
    return b;
  });
  return () => CONTROL_SIZES.forEach(([size], i) => btns[i].setAttribute('aria-checked', String(settings.controlSize === size)));
}

// An on/off setting with a line under it saying what the current state does; returns its sync.
function switchRow(card: HTMLElement, key: 'esp' | 'swearFilter', label: L10n, onSub: L10n, offSub: L10n) {
  const row = el('div', 'set-row set-esp', card);
  const text = el('div', 'set-esp-text', row);
  el('span', 'set-label', text, tx(label));
  const sub = el('span', 'set-sub', text);
  const sw = el('button', 'set-switch', row);
  sw.type = 'button';
  sw.setAttribute('role', 'switch');
  const knob = el('span', 'switch-knob', sw);
  sw.onclick = () => {
    settings[key] = !settings[key];
    saveSettings();
  };
  return () => {
    sw.setAttribute('aria-checked', String(settings[key]));
    knob.textContent = tx(settings[key] ? SS.on : SS.off);
    sub.textContent = tx(settings[key] ? onSub : offSub);
  };
}

// Audio mix, radio station, ESP and the swear filter; every change applies and persists at once.
export function buildSettingsPanel(parent: HTMLElement) {
  const card = el('div', 'panel set-panel', parent);
  el('h3', 'set-title', card, tx(SS.settings));
  // A clicked toggle keeps focus, and the pause screen's Enter (resume) would also press it again.
  card.addEventListener('click', (e) => {
    if (e.target instanceof Element && e.target.closest('button')) (document.activeElement as HTMLElement | null)?.blur();
  });
  const syncs = [volumeRow(card, 'music', SS.music), volumeRow(card, 'sfx', SS.sfx), volumeRow(card, 'voice', SS.voice)];

  const radio = el('div', 'set-row set-radio', card);
  el('span', 'set-label', radio, tx(SS.radio));
  const dial = el('div', 'set-dial', radio);
  const prev = el('button', 'dial-btn', dial, '◀');
  prev.type = 'button';
  prev.setAttribute('aria-label', tx(SS.prev));
  const name = el('span', 'dial-name', dial);
  const next = el('button', 'dial-btn', dial, '▶');
  next.type = 'button';
  next.setAttribute('aria-label', tx(SS.next));
  const syncRadio = () => (name.textContent = RADIO_NAMES[settings.station % RADIO_NAMES.length]);
  prev.onclick = () => stepRadio(-1);
  next.onclick = () => stepRadio(1);

  const syncEsp = switchRow(card, 'esp', SS.esp, SS.esp_on, SS.esp_off);
  const syncSwear = switchRow(card, 'swearFilter', SS.swear, SS.swear_on, SS.swear_off);

  // Clip and FPS apply at once; a graphics tier is read at page load, so it waits for an explicit reload.
  const perf = el('div', 'set-perf', card);
  const draft = currentDraft();
  const syncReload = () => (reloadRow.hidden = draft.graphics === TIER);
  buildGraphicsOptions(perf, draft, true, () => {
    const { graphics } = settings;
    applyDraft(draft);
    settings.graphics = graphics; // the tier is only committed by "Apply and reload"
    saveSettings();
    syncReload();
  });
  const syncCtl = controlSizeGroup(perf);
  const reloadRow = el('div', 'set-reload', perf);
  el('span', 'set-sub', reloadRow, tx(GO.reload_note));
  const apply = el('button', 'btn btn-primary set-apply', reloadRow);
  apply.type = 'button';
  el('span', 'btn-label', apply, tx(GO.apply));
  syncReload();
  apply.onclick = () => {
    applyDraft(draft);
    saveSettings();
    location.reload();
  };
  refresh = () => {
    for (const f of syncs) f();
    syncRadio();
    syncEsp();
    syncSwear();
    syncCtl();
    card.classList.toggle('all-muted', settings.muteAll);
  };
  refresh();
  el('p', 'set-keys', card, 'M: ' + tx(SS.mute) + ' · B/N: ' + tx(SS.radio));
}
