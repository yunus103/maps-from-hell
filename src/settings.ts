// Player settings (audio mix, radio station, grip assist), persisted in localStorage.
const KEY = 'mfh.settings';

export type Channel = 'music' | 'sfx' | 'voice';

export const settings = {
  music: 0.8, // 0..1; 0.8 is the tuned mix
  sfx: 0.8,
  voice: 0.8,
  mute: { music: false, sfx: false, voice: false } as Record<Channel, boolean>,
  muteAll: false,
  station: 0, // index into the radio list
  esp: true, // grip assist: new players get a planted car; drifting is opt-in
  // null until the first-launch screen saves a choice; quality.ts reads it once at load, so a change needs a reload.
  graphics: null as GraphicsTier | null,
  clip: null as boolean | null, // null: platform default (desktop on, mobile off)
  fpsCap: 60 as FpsCap, // 0 = uncapped
};

export type GraphicsTier = 'low' | 'medium' | 'high';
export type FpsCap = 0 | 30 | 60;

try {
  const saved = JSON.parse(localStorage.getItem(KEY) ?? 'null');
  if (saved) Object.assign(settings, saved, { mute: { ...settings.mute, ...saved.mute } });
} catch {
  // No storage (private mode, node sims): defaults.
}

const listeners: (() => void)[] = [];
export const onSettingsChange = (f: () => void) => listeners.push(f);

export function saveSettings() {
  try {
    localStorage.setItem(KEY, JSON.stringify(settings));
  } catch {
    // Storage full or blocked: the change still applies this session.
  }
  for (const f of listeners) f();
}
