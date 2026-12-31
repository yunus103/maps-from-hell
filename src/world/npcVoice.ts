// Plays pedestrian bark lines and traffic drivers' shouts (game/npcBarks.ts picks them) from where the person
// stands: panned, fading with distance but held up for lines the player caused. Clips are fetched (compressed) up
// front and decoded on demand into a small LRU, so a line starts within a frame or two of its trigger. NPC lines are
// independent of YOLDAŞ: they play over her and duck her (and the radio) a little.
import { audioOut, audioUrl, decodeBuffer, setListener, setNpcDuck, worldPanner } from '../audio';
import { getLang } from '../game/lang';
import { settings } from '../settings';
import { clipName, maskSwears, type BleepList } from '../game/swears';
import { createNpcBarkPicker, estimateSeconds, type NpcPick, type PickerStats } from '../game/npcBarks';
import { DRIVER_VOICES, driverLines, driverShortLines, KADIN_CLIP, KADIN_SPEAKER, kadinLines, npcLines, NPC_SPEAKER } from '../game/npcLines';
import type { CityBark, DriverYell, L10n, Lang, SpeakerRef } from '../game/types';
import { playSfxAt } from '../sfx';
import { ARCHETYPES, type BarkTopic } from './pedCast';
import { clipBytes, fetchVoiceManifest, loadVoicePacks, voicePacksReady } from '../voiceClips';

const LINE_GAIN = 1.7;
// Distance curve (m): full level within NEAR_M, half at MID_M, silent at FAR_M. A line the player caused (hit,
// close pass, kadın sürücü) never drops under CAUSED_FLOOR while it plays: driving off must not swallow it.
const NEAR_M = 12;
const MID_M = 35;
const FAR_M = 65;
const CAUSED_FLOOR = 0.55;
const GAIN_TC = 0.05; // s
const MAX_YELLS = 8;
const MANIFEST_RETRY_S = 20;
const COLD_PATIENCE = 0.6; // s a clip not fetched yet may take (fetch + decode) before the line is dropped
const DECODED_MAX = 40; // decoded clips kept (LRU); compressed bytes are all kept (~4 MB in all)
const FETCH_PARALLEL = 3;
const NO_CLIP_SLOT = 1; // s an unvoiced line holds the slot (its sfx cue plays)
const TOPICS: BarkTopic[] = ['hit', 'near', 'horn', 'pass', 'stopTraffic', 'gather', 'argue'];

interface Manifest {
  clips: Partial<Record<Lang, Record<string, Record<string, number>>>>;
  bleep?: BleepList; // clips with a bleeped copy (Küfür filtresi)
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
const spoken = (text: string) => text.replaceAll('*', '').replace(/(^|[^.])\.\.(?!\.)/g, '$1.').trim(); // as tools/audio/lib.mjs, without its lookbehind (Safari before 16.4)

// Traffic drivers' shouts, queued by world/traffic.ts and drained by the next update (city.drainBarks only
// carries the pedestrians' barks).
const driverYells: DriverYell[] = [];
export function queueDriverYell(y: DriverYell) {
  if (driverYells.length < MAX_YELLS) driverYells.push(y);
}

// A line as it starts, for its speech bubble (ui/speechBubbles.ts): who says it, the text as shown (Küfür filtresi
// masks it like a subtitle), and how long it plays (an unvoiced line: how long it takes to read).
export type NpcLine = { who: SpeakerRef; text: string; seconds: number };
const lineListeners: ((l: NpcLine) => void)[] = [];
export function onNpcLine(cb: (l: NpcLine) => void) {
  lineListeners.push(cb);
}
function emitLine(p: NpcPick, seconds: number) {
  const raw = p.text[getLang()].replaceAll('*', '');
  const text = settings.swearFilter ? maskSwears(raw) : raw;
  for (const cb of lineListeners) cb({ who: p.who, text, seconds });
}

export type PlayDrop = 'noAudio' | 'noClip' | 'late';
export interface NpcVoiceStats {
  picker: PickerStats;
  played: number;
  dropped: Record<PlayDrop, number>;
  latencyMs: number[]; // trigger -> audio start (waiting for the slot included), per played line
  decodeMs: number[]; // pick -> audio start (fetch/decode only)
}

export interface NpcVoice {
  // Call every frame with city.drainBarks(); held = a cutscene owns the voice (nothing is said).
  // heading: the car's (CarSample.heading); the listener rides on the car.
  update(dt: number, barks: readonly CityBark[], carX: number, carZ: number, heading: number, held: boolean): void;
  isBusy(): boolean;
  stats(): NpcVoiceStats;
}

type Active = { gain: GainNode; x: number; z: number; caused: boolean; end: number };

// fallbackSfx: cue a sfx when a pedestrian's line has no clip. Drivers never get it: their car already honks.
export function createNpcVoice(opts: { fallbackSfx?: boolean } = {}): NpcVoice {
  const dev = new URLSearchParams(location.search).has('dev');
  const picker = createNpcBarkPicker();
  const bytes = new Map<string, ArrayBuffer>(); // url -> compressed clip; a failed one is fetched again next time
  const fetching = new Map<string, Promise<ArrayBuffer | null>>();
  const decoded = new Map<string, AudioBuffer>(); // LRU: most recent last
  const decoding = new Map<string, Promise<AudioBuffer | null>>();
  const stats: NpcVoiceStats = { picker: picker.stats, played: 0, dropped: { noAudio: 0, noClip: 0, late: 0 }, latencyMs: [], decodeMs: [] };
  let manifest: Manifest | null = null;
  let manifestTried = -Infinity;
  let now = 0;
  let busyUntil = 0;
  let active: Active | null = null;
  let kadinClip: AudioBuffer | null = null; // the owner's clip, once it is in public/audio
  let token = 0; // bumps when a newer line takes over a pending decode

  const urlOf = (speaker: string, lang: Lang, text: string) => {
    const hash = clipHash(speaker, lang, spoken(text));
    if (manifest?.clips[lang]?.[speaker]?.[hash] === undefined) return null;
    const file = clipName(hash, lang, speaker, text, manifest.bleep, settings.swearFilter);
    return file && audioUrl(`voice/${lang}/${speaker}/${file}.mp3`);
  };

  function fetchBytes(url: string): Promise<ArrayBuffer | null> {
    if (bytes.has(url)) return Promise.resolve(bytes.get(url)!);
    let p = fetching.get(url);
    if (!p) {
      p = clipBytes(url).then((b) => {
        if (b) bytes.set(url, b);
        fetching.delete(url);
        return b;
      });
      fetching.set(url, p);
    }
    return p;
  }

  function remember(url: string, buf: AudioBuffer) {
    decoded.delete(url);
    decoded.set(url, buf);
    while (decoded.size > DECODED_MAX) decoded.delete(decoded.keys().next().value!);
  }

  function decode(url: string): Promise<AudioBuffer | null> {
    const hit = decoded.get(url);
    if (hit) {
      remember(url, hit);
      return Promise.resolve(hit);
    }
    let p = decoding.get(url);
    if (!p) {
      // decodeAudioData detaches its input: hand it a copy so the compressed bytes stay cached.
      p = fetchBytes(url)
        .then((b) => (b ? decodeBuffer(b.slice(0)) : null))
        .then((buf) => {
          decoding.delete(url);
          if (buf) remember(url, buf);
          return buf;
        });
      decoding.set(url, p);
    }
    return p;
  }

  // Every line an NPC or driver can say, compressed (a build: one pack; the dev server: a few files at a time);
  // then a warm set decoded (the one-word shouts and one hit / near line per voice) so the first lines start at once too.
  function preload() {
    const lang = getLang();
    const all: string[] = [];
    const warm: string[] = [];
    const add = (speaker: string, lines: readonly L10n[], warmN = 0) =>
      lines.forEach((l, i) => {
        const u = urlOf(speaker, lang, l[lang]);
        if (!u || all.includes(u)) return;
        all.push(u);
        if (i < warmN) warm.push(u);
      });
    for (const sp of DRIVER_VOICES) add(sp, driverShortLines(), 4);
    add(KADIN_SPEAKER, kadinLines(), 2);
    for (const arch of ARCHETYPES) for (const tp of TOPICS) add(NPC_SPEAKER[arch], npcLines(arch, tp), tp === 'hit' || tp === 'near' ? 1 : 0);
    for (const sp of DRIVER_VOICES) for (const tp of ['hit', 'near'] as const) add(sp, driverLines(tp));
    if (voicePacksReady()) {
      void loadVoicePacks(['npc']).then(() => warm.forEach((u) => void decode(u)));
      return;
    }
    let next = 0;
    const worker = (): Promise<void> => (next < all.length ? fetchBytes(all[next++]).then(worker) : Promise.resolve());
    Promise.all(Array.from({ length: FETCH_PARALLEL }, worker)).then(() => warm.forEach((u) => void decode(u)));
  }

  function loadManifest() {
    manifestTried = now;
    fetchVoiceManifest()
      .then((m) => {
        if (!m) return;
        const first = !manifest;
        manifest = m;
        if (first) preload();
      })
      .catch(() => {});
  }
  // On the first update with audio unlocked: the pack is ~9 MB, and before that nothing can be heard anyway, while
  // the map still wants the connection.
  let loading = false;
  function load() {
    loading = true;
    loadManifest();
    // The owner's kadın sürücü clip (optional): a missing file just leaves the placeholder lines.
    fetch(audioUrl(KADIN_CLIP))
      .then((r) => (r.ok ? r.arrayBuffer() : null))
      .then((b) => (b ? decodeBuffer(b) : null))
      .then((buf) => (kadinClip = buf))
      .catch(() => {});
  }

  function distGain(d: number, caused: boolean) {
    const g = d <= NEAR_M ? 1 : d <= MID_M ? 1 - (0.5 * (d - NEAR_M)) / (MID_M - NEAR_M) : d <= FAR_M ? 0.5 * (1 - (d - MID_M) / (FAR_M - MID_M)) : 0;
    return caused ? Math.max(g, CAUSED_FLOOR) : g;
  }

  function start(p: NpcPick, buf: AudioBuffer, carX: number, carZ: number, pickedAt: number, waitMs: number): boolean {
    const o = audioOut();
    if (!o) return false;
    const src = o.ac.createBufferSource();
    src.buffer = buf;
    const caused = p.topic === 'hit' || p.topic === 'near' || p.topic === 'kadin';
    const gain = o.ac.createGain();
    gain.gain.value = LINE_GAIN * distGain(Math.hypot(p.x - carX, p.z - carZ), caused);
    gain.connect(o.out);
    const pan = worldPanner(o.ac, p.x, p.z, gain);
    pan.rolloffFactor = 0; // distance is ours (distGain); the panner only places it left / right
    src.connect(pan);
    src.start();
    emitLine(p, buf.duration);
    active = { gain, x: p.x, z: p.z, caused, end: now + buf.duration };
    busyUntil = active.end;
    setNpcDuck(true);
    stats.played++;
    stats.latencyMs.push(Math.round(waitMs + performance.now() - pickedAt));
    stats.decodeMs.push(Math.round(performance.now() - pickedAt));
    if (dev) console.debug(`[npc] ${p.arch}/${p.topic} +${stats.latencyMs[stats.latencyMs.length - 1]} ms: ${p.text[getLang()]}`);
    return true;
  }

  function noClip(p: NpcPick) {
    stats.dropped.noClip++;
    emitLine(p, estimateSeconds(p.text[getLang()]));
    busyUntil = now + Math.min(NO_CLIP_SLOT, estimateSeconds(p.text[getLang()]));
    if (opts.fallbackSfx && p.arch !== 'driver' && p.arch !== 'kadin') playSfxAt('ped_hey', p.x, p.z, p.topic === 'hit' ? 1.3 : 1);
    if (dev) console.debug(`[npc] ${p.arch}/${p.topic} (no clip): ${p.text.tr}`);
  }

  function play(p: NpcPick, carX: number, carZ: number) {
    const pickedAt = performance.now();
    const waitMs = (now - p.since) * 1000;
    if (!audioOut()) return void stats.dropped.noAudio++;
    if (p.topic === 'kadin' && kadinClip) return void start(p, kadinClip, carX, carZ, pickedAt, waitMs);
    const lang = getLang();
    if (!manifest || (!manifest.clips[lang]?.[p.speaker] && now - manifestTried > MANIFEST_RETRY_S)) loadManifest();
    const url = urlOf(p.speaker, lang, p.text[lang]);
    if (!url) return noClip(p);
    const ready = decoded.get(url);
    if (ready) {
      remember(url, ready);
      return void start(p, ready, carX, carZ, pickedAt, waitMs);
    }
    // Not decoded yet: hold the slot while it decodes (bytes are normally cached: a few ms), give up when it is late.
    const mine = ++token;
    const cold = !bytes.get(url);
    busyUntil = now + COLD_PATIENCE;
    decode(url).then((buf) => {
      if (mine !== token) return;
      if (!buf) return noClip(p);
      if (cold && performance.now() - pickedAt > COLD_PATIENCE * 1000) {
        stats.dropped.late++;
        busyUntil = now;
        return;
      }
      start(p, buf, lastX, lastZ, pickedAt, waitMs);
    });
  }

  let lastX = 0;
  let lastZ = 0;
  const isReady = (speaker: string, text: L10n) => {
    const u = urlOf(speaker, getLang(), text[getLang()]);
    return !!u && decoded.has(u);
  };

  return {
    update(dt, barks, carX, carZ, heading, held) {
      now += dt;
      lastX = carX;
      lastZ = carZ;
      setListener(carX, carZ, heading);
      if (!loading && audioOut()) load();
      if (active) {
        const o = audioOut();
        if (now >= active.end || !o) {
          active = null;
          setNpcDuck(false);
        } else
          active.gain.gain.setTargetAtTime(LINE_GAIN * distGain(Math.hypot(active.x - carX, active.z - carZ), active.caused), o.ac.currentTime, GAIN_TC);
      }
      const p = picker.pick(now, barks, carX, carZ, held, now < busyUntil, driverYells, isReady);
      driverYells.length = 0;
      if (p) play(p, carX, carZ);
    },
    isBusy: () => now < busyUntil,
    stats: () => stats,
  };
}
