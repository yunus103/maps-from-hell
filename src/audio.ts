import type { CarStats } from './car';
import { activeVehicle, type EngineSound } from './game/vehicles';
import { onSettingsChange, saveSettings, settings, type Channel } from './settings';

export const CUE_GAIN = 0.9; // sfx.ts's bus into the master
export const audioParams = { volume: 0.6 };
export const musicParams = { volume: 0.45 };

// Each station is a playlist: a track plays through, then crossfades into the next one.
const STATIONS = [
  ['radio_anatolian', 'radio_baglama_fuzz', 'radio_kornaya_bas'],
  ['radio_arabesk', 'radio_yagmurlu_kopru', 'radio_fantezi_gece'],
  ['radio_lofi', 'radio_gece_vardiyasi', 'radio_cay_molasi'],
  ['radio_kirmizi_isik', 'radio_sag_serit', 'radio_son_teslimat'],
] as const;
export type MusicTrack = 'title' | (typeof STATIONS)[number][number];
export type MusicSting = 'sting_shift_end' | 'jingle_payout' | 'sting_update';
// Station names are brand names, the same in both languages.
export const RADIO_NAMES = ['Anadolu FM', 'Arabesk 45', 'Boğaz Lo-fi', 'Kurye FM'];
const stationPos = STATIONS.map((s) => Math.floor(Math.random() * s.length)); // where each station is in its playlist
const MIX_DEFAULT = 0.8; // a channel slider at this value plays the tuned level

const VOICE_GAIN = 1.2; // clips peak around -3 dB
const MUSIC_FADE = 1.5; // s crossfade between loops
const DUCK_VOICE = 0.35; // loop level under speech
const DUCK_STING = 0.2; // loop level under a sting
const DUCK_TIME = 0.15; // s attack/release time constant
const DUCK_NPC_MUSIC = 0.5; // loop level under a pedestrian / driver line
const DUCK_NPC_VOICE = 0.75; // YOLDAŞ under a pedestrian / driver line: both are heard, the street on top
const AMB_DUCK_VOICE = 0.55; // city ambience level under speech
const SCREECH_SAMPLE_GAIN = 0.8; // the recorded loop vs the band-passed noise it replaces (similar RMS)

const DEG = Math.PI / 180;
// Short rev dip after an upshift; the car's own shift cut is about this long.
const SHIFT_DIP = 0.18;
// Impact (m/s) for the loudest thump, and the minimum gap between thumps so scraping doesn't machine-gun.
const IMPACT_FULL = 12;
const THUMP_GAP = 0.15;

type Engine = {
  o1: OscillatorNode; o2: OscillatorNode; o3: OscillatorNode; sub: GainNode; rough: GainNode; lp: BiquadFilterNode; gain: GainNode;
  profile: EngineSound | null; // the vehicle sound the oscillator types and mix currently match
};

let ac: AudioContext | null = null;
let out: GainNode; // overall volume (audioParams.volume)
let master: GainNode; // game sounds: engine, impacts, sfx; muted while the game is paused
let world: GainNode; // the car's and the city's running sounds, under the master; silent in the garage
let voiceBus: GainNode;
let musicBus: GainNode; // music volume
let musicDuck: GainNode; // loops only: dips under voice and stings
let ambBus: GainNode; // city ambience (ambience.ts), under the sfx master; dips under voice
let engine: Engine;
let screech: GainNode;
let wind: GainNode;
let gear = 1;
let shiftT = 0;
let noiseBuf: AudioBuffer;
let lastThump = 0;
let paused = false;
let screechBp: BiquadFilterNode;
let readyResolve: (c: AudioContext) => void;
const ready = new Promise<AudioContext>((r) => (readyResolve = r));

// Opening the audio device blocks a slow phone for up to half a second: done during the boot, not on the first tap.
let opened: AudioContext | null = null;
export function openAudioDevice() {
  try {
    opened = new AudioContext();
  } catch (err) {
    console.warn('no audio device, trying again on the next tap', err);
  }
}

// Browsers only allow audio after a user gesture, so the graph is built on the first key or click. Where the device
// can't be opened the game stays silent; the next gesture tries again.
function init() {
  if (ac) return;
  if (!opened) openAudioDevice();
  if (!opened) return;
  ac = opened;
  resumeAudio();
  out = ac.createGain();
  out.gain.value = audioParams.volume;
  out.connect(ac.destination);
  master = ac.createGain();
  master.gain.value = channelGain('sfx');
  master.connect(out);
  world = ac.createGain();
  world.gain.value = inGarage ? 0 : 1;
  world.connect(master);
  // Voice and music skip the pause mute: menus have music, and voice pauses itself (voice.ts).
  voiceBus = ac.createGain();
  voiceBus.gain.value = VOICE_GAIN * channelGain('voice');
  voiceBus.connect(out);
  musicBus = ac.createGain();
  musicBus.gain.value = musicLevel();
  musicBus.connect(out);
  musicDuck = ac.createGain();
  musicDuck.connect(musicBus);
  ambBus = ac.createGain();
  ambBus.connect(world);

  // Engine: firing-frequency saw + sub square + rough harmonic through a lowpass.
  const o1 = ac.createOscillator();
  const o2 = ac.createOscillator();
  const o3 = ac.createOscillator();
  o1.type = 'sawtooth';
  o2.type = 'square';
  o3.type = 'triangle';
  const rough = ac.createGain();
  rough.gain.value = 0.25;
  const lp = ac.createBiquadFilter();
  lp.type = 'lowpass';
  lp.Q.value = 2;
  const gain = ac.createGain();
  gain.gain.value = 0;
  const sub = ac.createGain();
  o1.connect(lp);
  o2.connect(sub).connect(lp);
  o3.connect(rough).connect(lp);
  lp.connect(gain).connect(world);
  for (const o of [o1, o2, o3]) o.start();
  engine = { o1, o2, o3, sub, rough, lp, gain, profile: null };

  // Tire screech: band-passed white noise.
  const buf = ac.createBuffer(1, ac.sampleRate * 2, ac.sampleRate);
  const ch = buf.getChannelData(0);
  for (let i = 0; i < ch.length; i++) ch[i] = Math.random() * 2 - 1;
  noiseBuf = buf;
  const noise = ac.createBufferSource();
  noise.buffer = buf;
  noise.loop = true;
  noise.start();
  const bp = ac.createBiquadFilter();
  bp.type = 'bandpass';
  bp.frequency.value = 2200;
  bp.Q.value = 4;
  screech = ac.createGain();
  screech.gain.value = 0;
  noise.connect(bp).connect(screech).connect(world);
  screechBp = bp;

  // Wind: the same noise, low-passed, rising with speed.
  const windNoise = ac.createBufferSource();
  windNoise.buffer = buf;
  windNoise.loop = true;
  windNoise.start(0, 1); // offset so it doesn't phase with the screech
  const windLp = ac.createBiquadFilter();
  windLp.type = 'lowpass';
  windLp.frequency.value = 700;
  wind = ac.createGain();
  wind.gain.value = 0;
  windNoise.connect(windLp).connect(wind).connect(world);
  readyResolve(ac);
  loadScreechLoop(ac);
}

addEventListener('keydown', init);
addEventListener('pointerdown', init);
// On touch only the end of the tap counts as the gesture.
addEventListener('pointerup', resumeAudio);
function resumeAudio() {
  if (ac && ac.state !== 'running' && !document.hidden) ac.resume().catch(() => {});
}

// A touch pointerdown carries no user activation, so a context built there starts suspended; the start screen's tap resumes it.
export function unlockAudio() {
  init();
  resumeAudio();
}
document.addEventListener('visibilitychange', () => {
  if (!ac) return;
  if (document.hidden) ac.suspend();
  else ac.resume();
});

// Collision: a falling low sine for the body thud plus a short low-passed noise crunch.
function thump(strength: number) {
  if (!ac) return;
  const t = ac.currentTime;
  if (t - lastThump < THUMP_GAP) return;
  lastThump = t;
  const peak = 0.15 + 0.45 * strength;

  const osc = ac.createOscillator();
  osc.frequency.setValueAtTime(90, t);
  osc.frequency.exponentialRampToValueAtTime(40, t + 0.25);
  const thud = ac.createGain();
  thud.gain.setValueAtTime(peak, t);
  thud.gain.exponentialRampToValueAtTime(0.001, t + 0.3);
  osc.connect(thud).connect(master);
  osc.start(t);
  osc.stop(t + 0.3);

  const noise = ac.createBufferSource();
  noise.buffer = noiseBuf;
  const lp = ac.createBiquadFilter();
  lp.type = 'lowpass';
  lp.frequency.value = 600 + 1400 * strength;
  const crunch = ac.createGain();
  crunch.gain.setValueAtTime(peak * 0.6, t);
  crunch.gain.exponentialRampToValueAtTime(0.001, t + 0.18);
  noise.connect(lp).connect(crunch).connect(master);
  noise.start(t, Math.random());
  noise.stop(t + 0.18);
}

// The full mix (game sounds, music, voice) at the player's volumes, for the clip recorder.
export function audioMix(): { ac: AudioContext; out: AudioNode } | null {
  return ac ? { ac, out } : null;
}

// For one-shot cues (sfx.ts): they go through the master gain so pause/mute applies to them too.
export function audioOut(): { ac: AudioContext; out: AudioNode } | null {
  return ac ? { ac, out: master } : null;
}

// City ambience: a bus under the sfx master (slider, mute, pause), ducked under YOLDAŞ with the music.
export function ambienceOut(): { ac: AudioContext; out: AudioNode } | null {
  return ac ? { ac, out: ambBus } : null;
}

// Settings slider × mute flags for one channel (1 = the tuned level).
function channelGain(ch: Channel): number {
  return settings.muteAll || settings.mute[ch] ? 0 : settings[ch] / MIX_DEFAULT;
}

function applyMix() {
  if (!ac) return;
  const t = ac.currentTime;
  master.gain.setTargetAtTime(sfxGain(), t, 0.05);
  musicBus.gain.setTargetAtTime(musicLevel(), t, 0.05);
  voiceBus.gain.setTargetAtTime(VOICE_GAIN * channelGain('voice') * (npcTalking ? DUCK_NPC_VOICE : 1), t, 0.05);
}
onSettingsChange(applyMix);

// world/npcVoice.ts: a pedestrian or driver line is playing (dips the music and YOLDAŞ a little).
let npcTalking = false;
export function setNpcDuck(on: boolean) {
  if (on === npcTalking) return;
  npcTalking = on;
  applyMix();
  applyDuck();
}

// speechSynthesis volume (0..1) for the voice fallback, which bypasses the voice bus.
export const ttsVolume = () => Math.min(1, channelGain('voice'));

// The garage is open over a paused game: its own sounds (till, horns, engine) play, the car's and the city's don't.
let inGarage = false;
export function setGarageAudio(on: boolean) {
  inGarage = on;
  if (!ac) return;
  master.gain.setTargetAtTime(sfxGain(), ac.currentTime, 0.05);
  world.gain.setTargetAtTime(on || inBuildScene ? 0 : 1, ac.currentTime, 0.05);
}
// The same for a cutscene of the scrap car (ui/buildScenePlayer.ts), which plays over a menu; there is no music in it.
let inBuildScene = false;
export function setBuildSceneAudio(on: boolean) {
  inBuildScene = on;
  if (!ac) return;
  master.gain.setTargetAtTime(sfxGain(), ac.currentTime, 0.05);
  world.gain.setTargetAtTime(on || inGarage ? 0 : 1, ac.currentTime, 0.05);
  musicBus.gain.setTargetAtTime(musicLevel(), ac.currentTime, SCENE_MUSIC_FADE);
}
const musicLevel = () => (inBuildScene ? 0 : musicParams.volume * channelGain('music'));
const SCENE_MUSIC_FADE = 0.25; // s, time constant
const SCENE_CUT = 0.2; // s
/** A cutscene's own way to the speakers: whatever it has started is gone with cut(). `cues` is for sfx.ts, as loud as its bus. */
export interface SceneMix { sfx: AudioNode; cues: AudioNode; voice: AudioNode; cut(): void }
export function sceneMix(): SceneMix | null {
  if (!ac) return null;
  const c = ac;
  const gain = (to: AudioNode, level = 1) => {
    const g = c.createGain();
    g.gain.value = level;
    g.connect(to);
    return g;
  };
  const sfx = gain(master);
  const voice = gain(voiceBus);
  return {
    sfx, voice, cues: gain(sfx, CUE_GAIN),
    cut() {
      for (const g of [sfx, voice]) {
        g.gain.setTargetAtTime(0, c.currentTime, SCENE_CUT / 4);
        setTimeout(() => g.disconnect(), SCENE_CUT * 2000);
      }
    },
  };
}
const sfxGain = () => (paused && !inGarage && !inBuildScene ? 0 : channelGain('sfx'));

// Mutes game sounds via the master gain; the engine graph keeps running so resuming is seamless. Music and voice go on.
export function setAudioPaused(p: boolean) {
  paused = p;
  if (!ac) return;
  master.gain.setTargetAtTime(sfxGain(), ac.currentTime, 0.05);
  out.gain.setTargetAtTime(audioParams.volume, ac.currentTime, 0.05);
}

// ---------- Sample playback (voice clips, sampled sfx, music) ----------

export const audioUrl = (path: string) => `${import.meta.env.BASE_URL}audio/${path}`;

// Decoding waits for the AudioContext (first gesture). The data is detached: pass a copy to keep it.
export function decodeBuffer(data: ArrayBuffer): Promise<AudioBuffer | null> {
  return ready
    .then((c) => c.decodeAudioData(data))
    .catch((e) => {
      console.warn('[audio] decode', e);
      return null;
    });
}

// Fetches and decodes a file; the fetch does not wait for a gesture. Callers cache.
export function fetchBuffer(url: string): Promise<AudioBuffer | null> {
  return fetch(url)
    .then((r) => (r.ok ? r.arrayBuffer() : Promise.reject(new Error(`${r.status} ${url}`))))
    .then(decodeBuffer)
    .catch((e) => {
      console.warn('[audio]', e);
      return null;
    });
}

// One-shot through the voice bus (no pause mute). Returns a stop function; onEnded fires only on a natural end.
export function playVoiceBuffer(buf: AudioBuffer, offset: number, onEnded: () => void, volume = 1, to: AudioNode = voiceBus): (() => void) | null {
  if (!ac) return null;
  const src = ac.createBufferSource();
  src.buffer = buf;
  if (volume === 1) src.connect(to);
  else {
    const gain = ac.createGain();
    gain.gain.value = volume;
    src.connect(gain).connect(to);
  }
  let stopped = false;
  src.onended = () => {
    if (!stopped) onEnded();
  };
  src.start(0, Math.min(offset, buf.duration));
  return () => {
    stopped = true;
    src.stop();
  };
}

// ---------- World-placed sounds (pedestrian lines and shouts) ----------
// Heard from the listener (the car, moved every frame by setListener): full level within REF m, fading to silence
// at WORLD_MAX m, panned left/right. They go through the world (sfx) channel, not YOLDAŞ's voice bus.
const WORLD_REF = 4;
export const WORLD_MAX = 36;
const EAR_Y = 1.3;

// heading: atan2(fwd.x, fwd.z), as CarSample.heading.
export function setListener(x: number, z: number, heading: number) {
  if (!ac) return;
  const l = ac.listener;
  const t = ac.currentTime;
  if (l.positionX) {
    l.positionX.setTargetAtTime(x, t, 0.02);
    l.positionY.setTargetAtTime(EAR_Y, t, 0.02);
    l.positionZ.setTargetAtTime(z, t, 0.02);
    l.forwardX.setTargetAtTime(Math.sin(heading), t, 0.05);
    l.forwardY.value = 0;
    l.forwardZ.setTargetAtTime(Math.cos(heading), t, 0.05);
    l.upX.value = 0;
    l.upY.value = 1;
    l.upZ.value = 0;
  } else {
    l.setPosition(x, EAR_Y, z); // older Safari
    l.setOrientation(Math.sin(heading), 0, Math.cos(heading), 0, 1, 0);
  }
}

// A panner at (x, z) feeding `to` (default: the sfx master); connect a source into it.
export function worldPanner(c: BaseAudioContext, x: number, z: number, to?: AudioNode): PannerNode {
  const p = new PannerNode(c, {
    panningModel: 'equalpower', distanceModel: 'linear', refDistance: WORLD_REF, maxDistance: WORLD_MAX, rolloffFactor: 1,
    positionX: x, positionY: EAR_Y + 0.3, positionZ: z,
  });
  p.connect(to ?? master);
  return p;
}

// A voice clip placed in the world at (x, z); null when audio is not unlocked yet.
export function playBufferAt(buf: AudioBuffer, x: number, z: number, gain: number, onEnded: () => void): (() => void) | null {
  if (!ac) return null;
  const src = ac.createBufferSource();
  src.buffer = buf;
  const g = ac.createGain();
  g.gain.value = gain;
  src.connect(g).connect(worldPanner(ac, x, z));
  src.onended = onEnded;
  src.start();
  return () => src.stop();
}

export const audioTime = () => ac?.currentTime ?? 0;

// Sampled cue through the master bus, like the synth cues. Loops until the returned stop() when loop is set.
export function playSampleBuffer(buf: AudioBuffer, gain: number, loop = false, to: AudioNode = master): (() => void) | null {
  if (!ac) return null;
  const src = ac.createBufferSource();
  src.buffer = buf;
  src.loop = loop;
  const g = ac.createGain();
  g.gain.value = gain;
  src.connect(g).connect(to);
  src.start();
  return () => src.stop();
}

// The recorded screech loop takes over the band-passed noise once it has loaded; updateAudio drives both the same way.
function loadScreechLoop(c: AudioContext) {
  fetchBuffer(audioUrl('sfx/screech_loop.mp3')).then((buf) => {
    if (!buf) return;
    const src = c.createBufferSource();
    src.buffer = buf;
    src.loop = true;
    const g = c.createGain();
    g.gain.value = SCREECH_SAMPLE_GAIN;
    src.connect(g).connect(screech);
    screechBp.disconnect();
    src.start();
  });
}

// ---------- Music ----------

type Loop = { track: MusicTrack; src: AudioBufferSourceNode; gain: GainNode };

const musicBufs = new Map<string, Promise<AudioBuffer | null>>(); // loops: current and previous only (each is ~25 MB decoded)
const MUSIC_CACHE = 2;
let loop: Loop | null = null;
let wanted: MusicTrack | null = null;
let nextTimer = 0; // radio: crossfade into the station's next track
let voiceDucked = false;
let stingsPlaying = 0;

function musicBuffer(name: MusicTrack | MusicSting, keep: boolean): Promise<AudioBuffer | null> {
  let p = musicBufs.get(name);
  if (p) {
    musicBufs.delete(name);
    musicBufs.set(name, p);
    return p;
  }
  p = fetchBuffer(audioUrl(`music/${name}.mp3`));
  if (!keep) return p;
  musicBufs.set(name, p);
  while (musicBufs.size > MUSIC_CACHE) musicBufs.delete(musicBufs.keys().next().value!);
  return p;
}

function applyDuck() {
  if (!ac) return;
  const level = Math.min(voiceDucked ? DUCK_VOICE : 1, stingsPlaying > 0 ? DUCK_STING : 1, npcTalking ? DUCK_NPC_MUSIC : 1);
  musicDuck.gain.setTargetAtTime(level, ac.currentTime, DUCK_TIME);
  ambBus.gain.setTargetAtTime(voiceDucked || npcTalking ? AMB_DUCK_VOICE : 1, ac.currentTime, DUCK_TIME);
}

function fadeOut(l: Loop | null, fade: number) {
  if (!l || !ac) return;
  const t = ac.currentTime;
  l.gain.gain.cancelScheduledValues(t);
  l.gain.gain.setValueAtTime(l.gain.gain.value, t);
  l.gain.gain.linearRampToValueAtTime(0, t + fade);
  l.src.stop(t + fade + 0.05);
}

// Crossfades to a looping track. Safe to call before the first gesture: it starts once audio is allowed.
// A radio track also loops, so a late timer (suspended tab) never leaves silence; the timer moves the playlist on.
export async function playMusic(track: MusicTrack, fade = MUSIC_FADE): Promise<void> {
  if (wanted === track) return;
  wanted = track;
  clearTimeout(nextTimer);
  const buf = await musicBuffer(track, true);
  if (wanted !== track || !buf || !ac) return;
  const st = radioStation();
  if (st !== null) nextTimer = window.setTimeout(() => nextTrack(st), Math.max(buf.duration - MUSIC_FADE, 1) * 1000);
  const t = ac.currentTime;
  const gain = ac.createGain();
  gain.gain.setValueAtTime(0, t);
  gain.gain.linearRampToValueAtTime(1, t + fade);
  gain.connect(musicDuck);
  const src = ac.createBufferSource();
  src.buffer = buf;
  src.loop = true;
  src.connect(gain);
  src.start(t);
  fadeOut(loop, fade);
  loop = { track, src, gain };
}

export function stopMusic(fade = MUSIC_FADE) {
  wanted = null;
  clearTimeout(nextTimer);
  fadeOut(loop, fade);
  loop = null;
}

const stationTrack = (st: number) => STATIONS[st][stationPos[st]];

function nextTrack(st: number) {
  if (radioStation() !== st) return;
  stationPos[st] = (stationPos[st] + 1) % STATIONS[st].length;
  playMusic(stationTrack(st));
}

// Car radio: starts on the player's saved station.
export function startRadio(fade = MUSIC_FADE) {
  playMusic(stationTrack(settings.station % STATIONS.length), fade);
}

// Index of the station playing, or null when the radio is off (title music, silence).
export function radioStation(): number | null {
  const i = STATIONS.findIndex((s) => (s as readonly string[]).includes(wanted ?? ''));
  return i >= 0 ? i : null;
}

// Next/previous station: saved as the preferred one, and tuned in right away if the radio is on.
export function stepRadio(dir: 1 | -1) {
  settings.station = (settings.station + dir + STATIONS.length) % STATIONS.length;
  saveSettings();
  if (radioStation() !== null) playMusic(stationTrack(settings.station), 0.6);
}

// One-shot over the music bus; the loop dips under it.
export async function playSting(sting: MusicSting): Promise<void> {
  const buf = await musicBuffer(sting, false);
  if (!buf || !ac) return;
  const src = ac.createBufferSource();
  src.buffer = buf;
  src.connect(musicBus);
  stingsPlaying++;
  applyDuck();
  src.onended = () => {
    stingsPlaying--;
    applyDuck();
  };
  src.start();
}

export function setMusicVolume(v: number) {
  musicParams.volume = v;
  applyMix();
}

// voice.ts holds this on while a line is audible.
export function setMusicDuck(on: boolean) {
  if (on === voiceDucked) return;
  voiceDucked = on;
  applyDuck();
}

// Cutscenes pull the car's own loops (engine, screech, wind) down so the spoken beats carry.
const SCENE_DUCK = 0.3;
let sceneDuck = 1;
export function setSceneDuck(on: boolean) {
  sceneDuck = on ? SCENE_DUCK : 1;
}

// Oscillator types only change here, when the active vehicle's engine voice changes.
function applyEngineProfile(snd: EngineSound, t: number) {
  engine.profile = snd;
  engine.o1.type = snd.electric ? 'sine' : 'sawtooth';
  engine.o2.type = snd.electric ? 'sine' : 'square';
  engine.o3.type = snd.electric ? 'sine' : 'triangle';
  engine.sub.gain.setTargetAtTime(snd.sub, t, 0.05);
  engine.rough.gain.setTargetAtTime(snd.rough, t, 0.05);
}

const REV_S = 1.5;

// Two blips of the throttle in this engine's voice: a part just fitted or tried on in the garage.
export function revEngine(snd: EngineSound) {
  if (!ac) return;
  const t = ac.currentTime;
  const lp = ac.createBiquadFilter();
  lp.type = 'lowpass';
  lp.Q.value = 2;
  const g = ac.createGain();
  g.gain.setValueAtTime(0.0001, t);
  g.gain.linearRampToValueAtTime(0.12 * snd.vol, t + 0.08);
  g.gain.setValueAtTime(0.12 * snd.vol, t + REV_S - 0.35);
  g.gain.linearRampToValueAtTime(0.0001, t + REV_S);
  lp.connect(g).connect(master);
  const blips: [number, number][] = [[0, 0.1], [0.22, 0.6], [0.5, 0.2], [0.85, 1], [REV_S, 0.1]]; // [s, revs 0..1]
  const voices: [OscillatorType, number, number][] = snd.electric
    ? [['sine', 1, 1], ['sine', 0.5, snd.sub], ['sine', 2.02, snd.rough]]
    : [['sawtooth', 1, 1], ['square', 0.5, snd.sub], ['triangle', 2.02, snd.rough]];
  for (const [type, ratio, level] of voices) {
    const o = ac.createOscillator();
    o.type = type;
    const mix = ac.createGain();
    mix.gain.value = level;
    o.connect(mix).connect(lp);
    for (const [at, rev] of blips) {
      const f = ((snd.idle + rev * snd.span) / 30) * ratio;
      if (at === 0) o.frequency.setValueAtTime(f, t);
      else o.frequency.linearRampToValueAtTime(f, t + at);
    }
    o.start(t);
    o.stop(t + REV_S);
  }
  for (const [at, rev] of blips) {
    const f = snd.lpBase + rev * (snd.lpRev + snd.lpThr);
    if (at === 0) lp.frequency.setValueAtTime(f, t);
    else lp.frequency.linearRampToValueAtTime(f, t + at);
  }
}

/** An engine that runs for as long as a cutscene wants it to, in this vehicle's voice. revs: 0 idle .. 1 */
export interface EngineVoice { rev(revs: number, volume: number, glide?: number): void; stop(fade?: number): void }
export function startEngineVoice(snd: EngineSound, to: AudioNode): EngineVoice | null {
  if (!ac) return null;
  const c = ac;
  const lp = c.createBiquadFilter();
  lp.type = 'lowpass';
  lp.Q.value = 2;
  lp.frequency.value = snd.lpBase;
  const g = c.createGain();
  g.gain.value = 0;
  lp.connect(g).connect(to);
  const voices = ([['sawtooth', 1, 1], ['square', 0.5, snd.sub], ['triangle', 2.02, snd.rough]] as const).map(([type, ratio, level]) => {
    const o = c.createOscillator();
    o.type = type;
    o.frequency.value = (snd.idle / 30) * ratio;
    const mix = c.createGain();
    mix.gain.value = level;
    o.connect(mix).connect(lp);
    o.start();
    return { o, ratio };
  });
  return {
    rev(revs, volume, glide = 0.06) {
      const t = c.currentTime;
      for (const { o, ratio } of voices) o.frequency.setTargetAtTime(((snd.idle + revs * snd.span) / 30) * ratio, t, glide);
      lp.frequency.setTargetAtTime(snd.lpBase + revs * (snd.lpRev + snd.lpThr), t, glide);
      g.gain.setTargetAtTime(0.12 * snd.vol * volume, t, glide);
    },
    stop(fade = 0.3) {
      g.gain.setTargetAtTime(0, c.currentTime, fade / 3);
      for (const { o } of voices) o.stop(c.currentTime + fade * 1.5);
    },
  };
}

export function updateAudio(dt: number, stats: CarStats, throttle: number, maxSpeed: number, impact: number) {
  if (!ac) return;
  const t = ac.currentTime;
  if (impact > 0 && !paused) thump(Math.min(impact / IMPACT_FULL, 1));
  master.gain.setTargetAtTime(sfxGain(), t, 0.05);
  out.gain.setTargetAtTime(audioParams.volume, t, 0.05);

  const snd = activeVehicle().sound;
  if (snd !== engine.profile) applyEngineProfile(snd, t);
  let rev: number;
  let gain: number;
  if (snd.electric) {
    // No gearbox: the motor whine is road speed, gliding up and down without steps, and near silent at rest.
    rev = Math.min(stats.speed / maxSpeed, 1);
    gain = 0.008 + throttle * 0.02 + rev * 0.03;
  } else {
    // Revs come from the car's gearbox so what you hear matches how it pulls.
    if (stats.gear > gear) shiftT = SHIFT_DIP;
    gear = stats.gear;
    shiftT = Math.max(0, shiftT - dt);
    rev = Math.max(stats.rpm - (shiftT > 0 ? 0.15 : 0), 0);
    // Spinning rears in a drift: revs follow the throttle more than road speed.
    if (stats.drifting) rev = Math.max(rev, 0.55 + throttle * 0.35);
    gain = 0.05 + throttle * 0.045 + rev * 0.02;
  }
  const rpm = snd.idle + rev * snd.span + throttle * (snd.electric ? 0 : 250);
  const f = rpm / 30;
  // Electric pitch glides slower: a whine that jumps reads as a gear change.
  const glide = snd.electric ? 0.15 : 0.05;
  engine.o1.frequency.setTargetAtTime(f, t, glide);
  engine.o2.frequency.setTargetAtTime(f * 0.5, t, glide);
  engine.o3.frequency.setTargetAtTime(f * 2.02, t, glide);
  engine.lp.frequency.setTargetAtTime(snd.lpBase + rev * snd.lpRev + throttle * snd.lpThr + (stats.boosting ? 600 : 0), t, 0.08);
  engine.gain.gain.setTargetAtTime(gain * snd.vol * sceneDuck, t, 0.08);

  const slide = Math.min(Math.max((stats.rearSlip - 8 * DEG) / (20 * DEG), 0), 1);
  const speedT = Math.min(stats.speed / 8, 1);
  screech.gain.setTargetAtTime(slide * speedT * 0.07 * sceneDuck, t, 0.05);

  const windT = Math.min(stats.speed / maxSpeed, 1);
  wind.gain.setTargetAtTime(windT * windT * 0.06 * sceneDuck, t, 0.1);
}
