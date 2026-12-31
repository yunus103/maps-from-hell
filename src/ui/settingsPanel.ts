import './settings.css';
import type { L10n } from '../game/types';
import { tx } from '../game/lang';
import { RADIO_NAMES, stepRadio } from '../audio';
import { onSettingsChange, saveSettings, settings, type Channel, type ControlSize } from '../settings';
import { unlocked } from '../game/unlocks';
import { codesRow } from './codesRow';
import { el } from './hud';
import { S } from './strings';
import { applyDraft, buildGraphicsOptions, checkTierChange, currentDraft, GO } from './graphicsOptions';
import { TIER } from '../quality';
import { dialogTabs, openDialog } from './dialog';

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
  furious: { en: 'YOLDAŞ is always livid', tr: 'YOLDAŞ hep küplere binmiş' },
  furious_on: { en: 'She starts the shift like that, and nothing calms her down.', tr: 'Vardiyaya öyle başlar, ne yapsan sakinleşmez.' },
  furious_off: { en: 'Her mood depends on how you treat her.', tr: 'Ruh hali senin ona nasıl davrandığına bağlı.' },
  on: { en: 'ON', tr: 'AÇIK' },
  off: { en: 'OFF', tr: 'KAPALI' },
  prev: { en: 'Previous station', tr: 'Önceki istasyon' },
  next: { en: 'Next station', tr: 'Sonraki istasyon' },
  tab_sound: { en: 'Sound', tr: 'Ses' },
  tab_graphics: { en: 'Graphics', tr: 'Grafik' },
  tab_gameplay: { en: 'Gameplay', tr: 'Oynanış' },
  tab_controls: { en: 'Controls', tr: 'Kontroller' },
  how_title: { en: 'How to play', tr: 'Nasıl oynanır' },
  how_goal: {
    en: 'Pick an order, follow YOLDAŞ to the pickup, then to the customer. Fast and in one piece pays best. If your rating falls under 3.0 you are suspended.',
    tr: "Bir sipariş seç, YOLDAŞ'ın tarifiyle önce alışa sonra müşteriye git. Hızlı ve sağlam teslimat daha çok kazandırır. Puanın 3,0'ın altına düşerse askıya alınırsın.",
  },
  key_space: { en: 'Space', tr: 'Boşluk' },
  key_gas: { en: 'Gas', tr: 'Gaz' },
  key_brake: { en: 'Brake / reverse', tr: 'Fren / geri' },
  key_steer: { en: 'Steer', tr: 'Direksiyon' },
  key_handbrake: { en: 'Handbrake', tr: 'El freni' },
  key_horn: { en: 'Horn', tr: 'Korna' },
  key_reset: { en: 'Reset the car', tr: 'Aracı sıfırla' },
  key_radio: { en: 'Radio station', tr: 'Radyo istasyonu' },
  key_pause: { en: 'Pause', tr: 'Duraklat' },
  key_lang: { en: 'Language (menus)', tr: 'Dil (menülerde)' },
} satisfies Record<string, L10n>;

// The key guide (controls tab): keys split on spaces, one <kbd> each.
const KEYS: [string | L10n, L10n][] = [
  ['W ↑', SS.key_gas],
  ['S ↓', SS.key_brake],
  ['A D ← →', SS.key_steer],
  [SS.key_space, SS.key_handbrake],
  ['H', SS.key_horn],
  ['R', SS.key_reset],
  ['B N', SS.key_radio],
  ['M', SS.mute],
  ['Esc P', SS.key_pause],
  ['L', SS.key_lang],
];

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
function switchRow(card: HTMLElement, key: 'esp' | 'swearFilter' | 'alwaysFurious', label: L10n, onSub: L10n, offSub: L10n) {
  const row = el('div', 'set-row set-esp', card);
  row.dataset.set = key;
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

export type SettingsTab = 'sound' | 'graphics' | 'gameplay' | 'controls';
const TABS: { id: SettingsTab; label: L10n }[] = [
  { id: 'sound', label: SS.tab_sound },
  { id: 'graphics', label: SS.tab_graphics },
  { id: 'gameplay', label: SS.tab_gameplay },
  { id: 'controls', label: SS.tab_controls },
];
let lastTab: SettingsTab = 'sound'; // reopening lands where the player left off

function soundTab(box: HTMLElement) {
  const syncs = [volumeRow(box, 'music', SS.music), volumeRow(box, 'sfx', SS.sfx), volumeRow(box, 'voice', SS.voice)];
  const radio = el('div', 'set-row set-radio', box);
  el('span', 'set-label', radio, tx(SS.radio));
  const dial = el('div', 'set-dial', radio);
  const prev = el('button', 'dial-btn', dial, '◀');
  prev.type = 'button';
  prev.setAttribute('aria-label', tx(SS.prev));
  const name = el('span', 'dial-name', dial);
  const next = el('button', 'dial-btn', dial, '▶');
  next.type = 'button';
  next.setAttribute('aria-label', tx(SS.next));
  prev.onclick = () => stepRadio(-1);
  next.onclick = () => stepRadio(1);
  return () => {
    for (const f of syncs) f();
    name.textContent = RADIO_NAMES[settings.station % RADIO_NAMES.length];
    box.classList.toggle('all-muted', settings.muteAll);
  };
}

// Clip and FPS apply at once; a graphics tier is read at page load, so it waits for an explicit reload.
function graphicsTab(box: HTMLElement) {
  const draft = currentDraft();
  const opts = el('div', 'set-perf', box);
  buildGraphicsOptions(opts, draft, () => {
    const { graphics } = settings;
    applyDraft(draft);
    settings.graphics = graphics; // the tier is only committed by "Apply and reload"
    saveSettings();
    syncReload();
  });
  const reloadRow = el('div', 'set-reload', box);
  const note = el('span', 'set-sub', reloadRow, tx(GO.reload_note));
  const apply = el('button', 'btn btn-primary set-apply', reloadRow);
  apply.type = 'button';
  el('span', 'btn-label', apply, tx(GO.apply));
  const syncReload = () => (reloadRow.hidden = draft.graphics === TIER);
  syncReload();
  apply.onclick = () => checkTierChange(draft, apply, note, () => {
    applyDraft(draft);
    saveSettings();
    location.reload();
  });
  return () => {};
}

// ESP and YOLDAŞ's temper, then how the game works: the goal, the tip and the safe, and what gives a lie away. The swear
// filter is only there for whoever has entered its code, from that moment on.
function gameplayTab(box: HTMLElement) {
  const rows = el('div', 'set-rows', box);
  const syncEsp = switchRow(rows, 'esp', SS.esp, SS.esp_on, SS.esp_off);
  const syncFurious = switchRow(rows, 'alwaysFurious', SS.furious, SS.furious_on, SS.furious_off);
  let syncSwear: (() => void) | null = null;
  const how = el('section', 'set-how', box);
  el('h3', 'set-sec', how, tx(SS.how_title));
  el('p', 'set-how-p', how, tx(SS.how_goal));
  el('h4', 'set-how-h', how, tx(S.tip_help_title));
  el('p', 'set-how-p', how, tx(S.tip_help_body));
  el('h4', 'set-how-h', how, tx(S.lie_help_title));
  el('p', 'set-how-p', how, tx(S.lie_help_body));
  codesRow(box);
  return () => {
    syncEsp();
    syncFurious();
    if (unlocked('uncensored')) syncSwear ??= switchRow(rows, 'swearFilter', SS.swear, SS.swear_on, SS.swear_off);
    syncSwear?.();
  };
}

// Keyboard: the key guide. Touch: the control size (and no key guide; CSS picks by html.is-touch).
function controlsTab(box: HTMLElement) {
  const syncCtl = controlSizeGroup(box);
  const keys = el('dl', 'set-keylist', box);
  for (const [k, label] of KEYS) {
    const row = el('div', 'set-key', keys);
    const dt = el('dt', '', row);
    for (const part of (typeof k === 'string' ? k : tx(k)).split(' ')) el('kbd', 'kbd', dt, part);
    el('dd', '', row, tx(label));
  }
  return syncCtl;
}

const BUILDERS: Record<SettingsTab, (box: HTMLElement) => () => void> = {
  sound: soundTab, graphics: graphicsTab, gameplay: gameplayTab, controls: controlsTab,
};

// Settings in four tabs; every change applies and persists at once (graphics tier: on reload).
export function openSettings(host: HTMLElement, opener?: HTMLElement | null, tab = lastTab) {
  let tabs: ReturnType<typeof dialogTabs<SettingsTab>> | null = null;
  const d = openDialog(host, { cls: 'dlg-settings', title: SS.settings, opener, onKey: (e) => tabs?.key(e) ?? false, fieldFirst: true });
  tabs = dialogTabs(d, TABS, (id) => {
    lastTab = id;
    const box = el('div', `set-tab set-${id}`, d.body);
    refresh = BUILDERS[id](box);
    refresh();
  });
  tabs.select(tab);
  return d;
}
