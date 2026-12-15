// Plays pedestrian bark lines (game/npcBarks.ts picks them): a pre-generated clip when the voice manifest has
// one for (speaker, language, text), otherwise nothing (or a sfx cue, see fallbackSfx). Louder when closer.
import { audioUrl, fetchBuffer, playVoiceBufferAt } from '../audio';
import { getLang } from '../game/lang';
import { createNpcBarkPicker, estimateSeconds, HEAR_RANGE, type NpcPick } from '../game/npcBarks';
import type { CityBark, Lang } from '../game/types';
import { playSfx } from '../sfx';

const MAX_GAIN = 0.7; // below YOLDAŞ, who plays at 1 on the same bus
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

export interface NpcVoice {
  // Call every frame with city.drainBarks(); yoldasSpeaking = a YOLDAŞ/passenger subtitle is on.
  update(dt: number, barks: readonly CityBark[], carX: number, carZ: number, yoldasSpeaking: boolean): void;
  isBusy(): boolean;
}

// fallbackSfx: also cue a sfx when a line has no clip. Off by default: pedestrians.ts already plays the bark's
// own sfx (hey / bonk) when the bark is emitted, so this would double it.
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
    if (opts.fallbackSfx) playSfx('ped_hey', p.topic === 'hit' ? 1 : 0.7);
  }

  function gainAt(x: number, z: number, carX: number, carZ: number) {
    const k = Math.max(0, 1 - Math.hypot(x - carX, z - carZ) / HEAR_RANGE);
    return MAX_GAIN * k * Math.sqrt(k);
  }

  function play(p: NpcPick, carX: number, carZ: number) {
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
      if (!playVoiceBufferAt(buf, gainAt(p.x, p.z, carX, carZ), () => {})) fallback(p);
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
    update(dt, barks, carX, carZ, yoldasSpeaking) {
      now += dt;
      const p = picker.pick(now, barks, carX, carZ, yoldasSpeaking, now < busyUntil);
      if (p) play(p, carX, carZ);
    },
    isBusy: () => now < busyUntil,
  };
}
