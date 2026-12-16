// Plays pedestrian bark lines and traffic drivers' shouts (game/npcBarks.ts picks them): a pre-generated clip when
// the voice manifest has one for (speaker, language, text), otherwise nothing (or a sfx cue, see fallbackSfx). Both
// come from where the person stands (audio.ts world panner): clear up close, fading as the car drives away, panned.
import { audioOut, audioUrl, fetchBuffer, setListener, worldPanner } from '../audio';
import { getLang } from '../game/lang';
import { createNpcBarkPicker, estimateSeconds, type NpcPick } from '../game/npcBarks';
import type { CityBark, DriverYell, Lang } from '../game/types';
import { playSfxAt } from '../sfx';

const LINE_GAIN = 1.1; // stays under YOLDAŞ (voice bus, VOICE_GAIN 1.2 in audio.ts)
// Own falloff instead of audio.ts WORLD_REF/WORLD_MAX (4 / 36 m, tuned for the sfx cues): at those, players drove
// past before a line was heard. Full level within LINE_REF, silent at LINE_MAX (npcBarks HEAR_RANGE is 40 m).
const LINE_REF = 7;
const LINE_MAX = 50;
const MAX_YELLS = 8;
const MANIFEST_RETRY_S = 20;
const LOAD_PATIENCE = 1.5; // s a clip may take to load before the line is dropped

interface Manifest {
  clips: Partial<Record<Lang, Record<string, Record<string, number>>>>;
}

// Must match clipHash() in game/voice.ts and tools/audio/lib.mjs (and spoken() there for the text).
function clipHash(speaker: string, lang: Lang, text: string): string {
  const s = `${speaker}|${lang}|${text}`;
  let h1 = 0xdeadbeef;
  let h2 = 0x41c6ce57;
  for (let i = 0; i < s.length; i++) {
    const c = s.charCodeAt(i);
    h1 = Math.imul(h1 ^ c, 2654435761);
    h2 = Math.imul(h2 ^ c, 1597334677);
  }
  h1 = Math.imul(h1 ^ (h1 >>> 16), 2246822507) ^ Math.imul(h2 ^ (h2 >>> 13), 3266489909);
  h2 = Math.imul(h2 ^ (h2 >>> 16), 2246822507) ^ Math.imul(h1 ^ (h1 >>> 13), 3266489909);
  return (h2 >>> 0).toString(16).padStart(8, '0') + (h1 >>> 0).toString(16).padStart(8, '0');
}
const spoken = (text: string) => text.replaceAll('*', '').replace(/(?<!\.)\.\.(?!\.)/g, '.').trim();

// Traffic drivers' shouts, queued by world/traffic.ts and drained by the next update (city.drainBarks only
// carries the pedestrians' barks).
const driverYells: DriverYell[] = [];
export function queueDriverYell(y: DriverYell) {
  if (driverYells.length < MAX_YELLS) driverYells.push(y);
}

// A clip placed in the world at (x, z), through the sfx channel; false when audio is not unlocked yet.
function playAt(buf: AudioBuffer, x: number, z: number): boolean {
  const o = audioOut();
  if (!o) return false;
  const src = o.ac.createBufferSource();
  src.buffer = buf;
  const g = o.ac.createGain();
  g.gain.value = LINE_GAIN;
  const p = worldPanner(o.ac, x, z, o.out);
  p.refDistance = LINE_REF;
  p.maxDistance = LINE_MAX;
  src.connect(g).connect(p);
  src.start();
  return true;
}

export interface NpcVoice {
  // Call every frame with city.drainBarks(); yoldasSpeaking = a YOLDAŞ/passenger subtitle is on.
  // heading: the car's (CarSample.heading); the listener rides on the car.
  update(dt: number, barks: readonly CityBark[], carX: number, carZ: number, heading: number, yoldasSpeaking: boolean): void;
  isBusy(): boolean;
}

// fallbackSfx: also cue a sfx when a pedestrian's line has no clip. Off by default: pedestrians.ts already plays
// the bark's own sfx (hey / bonk) when the bark is emitted, so this would double it. Drivers never get it: their
// car already honks.
export function createNpcVoice(opts: { fallbackSfx?: boolean } = {}): NpcVoice {
  const dev = new URLSearchParams(location.search).has('dev');
  const picker = createNpcBarkPicker();
  const buffers = new Map<string, AudioBuffer | null>(); // url -> decoded (null = failed)
  const loading = new Set<string>();
  let manifest: Manifest | null = null;
  let manifestTried = -Infinity;
  let now = 0;
  let busyUntil = 0;

  function loadManifest() {
    manifestTried = now;
    fetch(audioUrl('voice/manifest.json'), { cache: 'no-cache' })
      .then((r) => (r.ok ? r.json() : Promise.reject(new Error(String(r.status)))))
      .then((m: Manifest) => (manifest = m))
      .catch(() => {});
  }

  function fallback(p: NpcPick) {
    if (opts.fallbackSfx && p.arch !== 'driver') playSfxAt('ped_hey', p.x, p.z, p.topic === 'hit' ? 1.3 : 1);
  }

  function play(p: NpcPick) {
    const lang = getLang();
    const text = spoken(p.text[lang]);
    if (!manifest || (!manifest.clips[lang]?.[p.speaker] && now - manifestTried > MANIFEST_RETRY_S)) loadManifest();
    const dur = manifest?.clips[lang]?.[p.speaker]?.[clipHash(p.speaker, lang, text)];
    if (dev) console.debug(`[npc] ${p.arch}/${p.topic} (${dur ? 'clip' : 'no clip'}): ${p.text[lang]}`);
    if (dur === undefined) {
      busyUntil = now + estimateSeconds(text);
      fallback(p);
      return;
    }
    const url = audioUrl(`voice/${lang}/${p.speaker}/${clipHash(p.speaker, lang, text)}.mp3`);
    busyUntil = now + dur + LOAD_PATIENCE;
    const start = (buf: AudioBuffer) => {
      busyUntil = now + buf.duration;
      if (!playAt(buf, p.x, p.z)) fallback(p);
    };
    const cached = buffers.get(url);
    if (cached) return start(cached);
    if (cached === null || loading.has(url)) return fallback(p);
    loading.add(url);
    const askedAt = now;
    fetchBuffer(url).then((buf) => {
      loading.delete(url);
      buffers.set(url, buf);
      if (buf && now - askedAt < LOAD_PATIENCE) start(buf);
    });
  }

  return {
    update(dt, barks, carX, carZ, heading, yoldasSpeaking) {
      now += dt;
      setListener(carX, carZ, heading);
      const p = picker.pick(now, barks, carX, carZ, yoldasSpeaking, now < busyUntil, driverYells);
      driverYells.length = 0;
      if (p) play(p);
    },
    isBusy: () => now < busyUntil,
  };
}
