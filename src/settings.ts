import { unlocked } from './game/unlocks';
import { readRecord, writeJSON } from './storage';

// Player settings (audio mix, radio station, grip assist, swear filter, YOLDAŞ's temper), persisted via storage.ts.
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
  swearFilter: true, // bleeped clips + masked texts; only the code (game/codes.ts) lets a player turn it off
  alwaysFurious: false, // YOLDAŞ stays Küplere binmiş, for players who came for her temper
  // null until the first launch saves the recommended tier; quality.ts reads it once at load, so a change needs a reload.
  graphics: null as GraphicsTier | null,
  clip: null as boolean | null, // null: platform default (desktop on, mobile off)
  fpsCap: 60 as FpsCap, // 0 = uncapped
  controlSize: 'medium' as ControlSize, // touch pedals and steering pad
};

export type GraphicsTier = 'ultra' | 'low' | 'medium' | 'high';
export type FpsCap = 0 | 30 | 60;
export type ControlSize = 'small' | 'medium' | 'large';

Object.assign(settings, readRecord(KEY, settings));
settings.station = Math.abs(Math.trunc(settings.station)); // an index; one too high wraps where it is used
if (!unlocked('uncensored')) settings.swearFilter = true; // whatever a save from before the code says

const listeners: (() => void)[] = [];
export const onSettingsChange = (f: () => void) => listeners.push(f);

export function saveSettings() {
  writeJSON(KEY, settings);
  for (const f of listeners) f();
}
