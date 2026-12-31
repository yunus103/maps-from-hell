import type { L10n, Lang, LineId, Mood, SayOptions, SayPriority, SayTextOptions, ShiftModifiers, Speaker, Subtitle, Voice, YoldasMood } from './types';
import { BASE_MODIFIERS } from './types';
import { getLang, tx } from './lang';
import { LINES, distText, lineText, moodTake } from './lines';
import { audioTime, audioUrl, decodeBuffer, playVoiceBuffer, setMusicDuck, ttsVolume } from '../audio';
import { onSettingsChange, settings } from '../settings';
import { clipName, dropMasks, maskSwears, type BleepList } from './swears';
import { clipBytes, fetchVoiceManifest, loadVoicePacks, voicePacksReady } from '../voiceClips';

const RATE = 1.05;
const PITCH = 1.1;
const PITCH_UP = 1.45; // YOLDAŞ on a system voice not known to be female (pickYoldas found none)
const HES_RATE = 0.8;
const HES_PITCH = 1.0;
const SUB_MIN = 2.5;
const SUB_MAX = 7;
const SUB_TAIL = 1.2;
const BETA_CHANCE = 0.5;
const READ_CHARS_PER_S = 14; // how long a line "plays" when it is only a subtitle
const PENDING_MAX_MS = 10000; // a nav line older than this is not replayed on the first gesture
// One speaking slot. Waiting lines are re-judged every frame (their valid() and how long they waited); when the
// slot frees up the next line is picked by tier: nav > critical > react > chatter.
const GAP = 0.6; // s of silence between two lines (none between a cut-in and its command)
// After a cutscene: the first line waits for the camera to come back, and for a while only the resume line, calls and
// commands get through (YOLDAŞ's small reactions and chatter queued by the scene's end would pile up on it).
const SETTLE_LEAD = 0.5;
const SETTLE = 3.5;
// Talk-time cap: YOLDAŞ's own reactions and any chatter only start while less than TALK_CAP of the last
// TALK_WINDOW seconds was speech. Nav and critical lines ignore it. TALK_CAP = 1 switches it off.
const TALK_CAP = 0.3;
const TALK_WINDOW = 20;
const WHISPER = 0.4; // × YOLDAŞ's volume while a passenger sleeps
const REACT_TTL = 3; // s a reaction may wait for the slot before it is out of date
const CHATTER_TTL = 1.5;
const NAV_TTL = 6; // a nav line without its own valid()
const CRITICAL_TTL = 30; // safety net only: critical lines are never dropped for waiting
// The navigator holds a call back while she can still finish (left()), so one that gets here is due: it waits this much
// longer and then cuts in.
const NAV_HOLD = 0.6; // s
const NAV_LATEST = 1.4; // s before the junction a call may still start after a line that ends first…
const CRITICAL_SPARE = 0.6; // …and s closer to it for the sake of a critical line
// A line only starts if it can end before her next call has to. The longer a critical one waits, the tighter a gap it takes.
const CRITICAL_SQUEEZE = 0.25; // s per s waited
const CUT_IN_AFTER = 0.6; // s into a YOLDAŞ line before a cut needs a cut-in ("Her neyse—"); earlier it is dropped silently
const CUT_IN_ETA = 4.5; // s: a closer junction leaves no time for a cut-in (clips run 1.2-3 s) before the command
const BURST = 3; // s: a reaction on the topic of a line that started this recently is folded into that line
const BURST_LINE_AT = 2; // folded crash events that call for re_crash_burst
const STALE_CUT = 0.8; // s: an out-of-date line with more than this left is cut even when nothing waits
const CALM_ETA = 8; // s: chatter waits while a junction is this close
const REPLAY_BEFORE = 0.5; // a cut critical line is replayed if less than this share of it had played
// A late clip holds its subtitle back this long (or for the line's ttl, if longer) before speechSynthesis takes over.
const CLIP_WAIT = 1.5;
const CLIP_CACHE = 64; // decoded clips kept (LRU); compressed bytes are all kept (YOLDAŞ files are ~15 KB)
const PRELOAD_FIRST = /^(ftue_|dir_|then_|shift_start|shift_board)/; // fetched before the rest of YOLDAŞ
const PRELOAD_PARALLEL = 4;
const MANIFEST_RETRY_MS = 20000; // a clip miss re-reads the manifest at most this often (clips generated meanwhile)

// System voice names (Windows/Edge, Chrome, macOS/iOS) known to be female or male.
const FEMALE =
  /\b(female|emel|seda|yelda|filiz|zira|hazel|susan|aria|jenny|libby|sonia|maisie|michelle|ana|emma|ava|natasha|clara|catherine|linda|heera|samantha|karen|moira|tessa|fiona|victoria|allison|serena|kate|zoe|nicky|veena|kathy|vicki|google us english)\b/i;
const MALE =
  /\b(male|ahmet|tolga|david|mark|george|guy|ryan|christopher|eric|brian|andrew|roger|steffan|william|james|richard|sean|thomas|alex|daniel|fred|tom|oliver|aaron|arthur|gordon|rishi|cem|ralph|bruce|albert)\b/i;

type Fallback = 'no-manifest' | 'no-lang-clips' | 'no-clip' | 'timeout' | 'decode-error';

let prefetchHook: ((id: LineId, params?: Record<string, string | number>, persona?: 'a' | 'b') => void) | null = null;

// Warms the clips of a line that is about to be said (every variant, params filled), e.g. re_picked_up with the
// dropoff name when an order is accepted.
export function prefetchLine(id: LineId, params?: Record<string, string | number>, persona?: 'a' | 'b') {
  prefetchHook?.(id, params, persona);
}

// Pre-generated clips (tools/audio/gen-voice.mjs): clips[lang][speaker][hash] = seconds.
interface Manifest {
  labels: Record<string, string>; // speaker label (en) -> speaker key
  clips: Partial<Record<Lang, Record<string, Record<string, number>>>>;
  bleep?: BleepList; // clips with a bleeped copy (Küfür filtresi)
}

// Must stay identical to clipHash() in tools/audio/lib.mjs.
export function clipHash(speaker: string, lang: Lang, text: string): string {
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

// Merge Update: SayOptions.persona 'b' (or a line's own persona) picks the second YOLDAŞ voice.
const yoldasKey = (o: object | undefined) => (o && 'persona' in o && o.persona === 'b' ? 'yoldas_b' : 'yoldas');

interface Clip {
  key: string; // speaker key
  url: string;
  dur: number;
  stop: (() => void) | null; // playing
  startedAt: number; // audio time the current run started
  offset: number; // s already played before the current run (pause/resume)
}

// Lines the player must hear in full: never dropped for waiting (only when their valid() says so), cut only by a
// nav line that waited NAV_HOLD_CRITICAL (and then replayed if they had barely started).
const CRITICAL = new Set<LineId>([
  'shift_start', 'shift_fixed', 'shift_board', 'shift_evening', 'shift_evening_low', 'shift_end', 'week_reached', 'week_missed', 'week_bet',
  're_tip', 're_five_star', 're_two_star', 're_one_star', 're_mess', 're_picked_up', 're_cancel', 're_suspended', 're_towed',
  're_crash_mine', 're_dead_end', 're_combo', 'two_taste', 'two_first', 'two_done', 'goal_done',
  'ftue_1', 'ftue_3', 'ftue_hint_tells', 'ftue_pickup', 'ftue_hired',
]);

// The day's update, and reactions the player must hear (mood changes, lie punchlines); the navigator gives them a valid() so a
// late one drops instead of playing out of context.
const MUST_HEAR = /^(mood_up_|mood_down_|crash_mine_|crash_own_|fx_|spite_won_|fell_|dodge_|detour_skip_|scenic_skip|ign_|confess_|morning_|door_wrong|upd_|night_)/;
// Her answers to being seen through or ignored: one she has just used would sound like a recording, so she says none.
const RESTED = /^(dodge_|detour_skip_|scenic_skip|ign_)/;
const REST = 180; // s

// Crash-like reactions share one topic, so a pile-up gets one line.
function topicOf(id: LineId): string {
  if (/^(re_crash|re_fake|re_dead_end|fk_)/.test(id)) return 'crash';
  if (id.startsWith('re_recalc')) return 'recalc';
  return id;
}

// 'cut' = the cut-in phrase played when a nav line cuts YOLDAŞ mid-sentence.
type Tier = SayPriority | 'critical' | 'cut';

interface Request {
  id: LineId | null; // null = free text (sayText)
  free: { text: L10n; o: SayTextOptions } | null;
  opts: SayOptions;
  critical: boolean; // CRITICAL line or sayText({ critical: true })
  tier: Tier;
  ttl: number; // s it may wait for the slot; 0 = the tier's default
  lang: Lang;
  wait: number; // s spent waiting
  seq: number; // order of say() calls
  valid: (() => boolean) | null;
  topic: string | null;
  yoldas: boolean;
  length: number | null; // s of its shortest take, worked out when first needed
  beat: boolean; // a cutscene beat (sayBeat): the only kind that plays while the voice is held
}

// The cutscene player's side of the voice (ui/cutscene.ts). While held, YOLDAŞ, passengers and calls are shut out:
// hold(true) cuts the line playing and drops everything queued, and say()/sayText() are ignored until hold(false).
export interface VoiceHold {
  hold(on: boolean): void;
  held(): boolean; // the navigator keeps its call for after the cutscene instead of losing it
  sayBeat(text: L10n, o: SayTextOptions): void;
  prefetchBeat(text: L10n, o: SayTextOptions): void; // warms the clip so the subtitle doesn't blink out between beats
  speaking(): boolean; // a beat is loading or playing (its subtitle may still linger after)
  beatSeconds(text: L10n, o: SayTextOptions): number | null; // length of the beat's clip; null = no clip
  left(): number; // s of the line now playing that a call should let finish; 0 = go ahead
  paused(): boolean; // the pause menu: the cutscene's own clock stops with the voice
}

interface Playing {
  sub: Subtitle;
  age: number;
  done: boolean; // speech (or the reading estimate) finished; subtitle lingers SUB_TAIL more
  doneAge: number;
  estimate: number; // forced finish age (safety net: Chrome sometimes never fires onend)
  readTime: number; // rough spoken length, to judge how much of a cut line was heard
  req: Request;
  token: number;
  audible: boolean; // speech or a clip is meant to be heard (ducks the music)
  clip: Clip | null; // a pre-generated clip plays instead of speechSynthesis
  tts: ((reason: Fallback) => void) | null; // speaks the line with speechSynthesis (the clip fallback)
  loadWait: number; // s waited for the clip to load; -1 = not waiting (subtitle shown, age running)
  loadLimit: number;
  talk: { a: number; b: number }; // speech interval for the talk-time cap
}

interface ClipEntry {
  buf: AudioBuffer | null;
  p: Promise<AudioBuffer | null>;
  err: 'fetch' | 'decode' | null;
}

export function createVoice(): Voice & VoiceHold {
  const synth = typeof speechSynthesis !== 'undefined' ? speechSynthesis : null;
  const picked: Record<Lang, SpeechSynthesisVoice | null> = { en: null, tr: null };
  const ranked: Record<Lang, SpeechSynthesisVoice[]> = { en: [], tr: [] }; // picked first, then the other voices
  const warned = new Set<Lang>();
  const yoldasMale: Record<Lang, boolean> = { en: false, tr: false };

  let mods: ShiftModifiers = BASE_MODIFIERS;
  let paused = false;
  let held = false;
  let whisper = false;
  let unlocked = false;
  let cur: Playing | null = null;
  let pending: Request[] = []; // waiting for the slot, in say() order
  let clock = 0; // s of unpaused voice time
  let quietSince = -Infinity; // clock the last line ended or was cut
  let settleUntil = -Infinity; // clock until which a cutscene's end lets only must-hear lines in
  // True from a cutscene's hold(false) to the next update(): the scene's resume callback runs right after hold(false)
  // and its lines (re_special, re_phone_dead…) are the point of the resume, not the clutter the settle window keeps out.
  let resumeOpen = false;
  let noGap = false; // a cut-in just played: its command follows at once
  let talk: { a: number; b: number }[] = []; // speech intervals, b = Infinity while playing
  const topicAt = new Map<string, number>(); // clock a line on the topic started
  let folded = 0; // crash events folded into the crash line that started last
  let turnEta: number | null = null;
  let room = Infinity; // s until her next call has to start
  let moodLevel: YoldasMood = 0;
  let pendingNav: (Request & { token: number; at: number }) | null = null;
  let token = 0;
  let seq = 0;
  let manifest: Manifest | null = null;
  let manifestAt = 0;
  const bytes = new Map<string, Promise<ArrayBuffer | null>>();
  const clipBufs = new Map<string, ClipEntry>();
  const preloadQ: string[] = [];
  let preloading = 0;
  let preloaded = false;
  const logged = new Set<string>();

  function fetchBytes(url: string): Promise<ArrayBuffer | null> {
    let b = bytes.get(url);
    if (!b) {
      b = clipBytes(url).then((data) => {
        if (!data) { // a network blip: the next try fetches again
          bytes.delete(url);
          clipBufs.delete(url);
        }
        return data;
      });
      bytes.set(url, b);
    }
    return b;
  }

  function clipBuffer(url: string): ClipEntry {
    let e = clipBufs.get(url);
    if (e) clipBufs.delete(url);
    else {
      const entry: ClipEntry = { buf: null, p: Promise.resolve(null), err: null };
      entry.p = fetchBytes(url).then(async (data) => {
        if (!data) {
          entry.err = 'fetch';
          return null;
        }
        entry.buf = await decodeBuffer(data.slice(0));
        if (!entry.buf) entry.err = 'decode';
        return entry.buf;
      });
      e = entry;
    }
    clipBufs.set(url, e);
    while (clipBufs.size > CLIP_CACHE) clipBufs.delete(clipBufs.keys().next().value!);
    return e;
  }

  // Background fetch (bytes only, decoded when said), a few at a time; lines being said fetch directly, ahead of it.
  function pump() {
    while (preloading < PRELOAD_PARALLEL && preloadQ.length) {
      const url = preloadQ.shift()!;
      if (bytes.has(url)) continue;
      preloading++;
      fetchBytes(url).then(() => {
        preloading--;
        pump();
      });
    }
  }

  // After the first gesture. A build has packs: directions/FTUE/tells, then reactions; the rest of YOLDAŞ (updates,
  // ads, chatter) is fetched per line when said. The dev server (no packs): every YOLDAŞ clip of the current
  // language, FTUE and directions first. Parameterised lines (re_picked_up per dropoff, sponsors…) only exist in the
  // manifest by hash, so the rest comes from there.
  function startPreload() {
    if (preloaded || !unlocked || !manifest) return;
    preloaded = true;
    if (voicePacksReady()) {
      void loadVoicePacks(['core', 'reactions']);
      return;
    }
    const lang = getLang();
    for (const id of Object.keys(LINES) as LineId[]) {
      if (!PRELOAD_FIRST.test(id)) continue;
      const l = LINES[id];
      for (const v of [l.text, ...(l.variants ?? [])]) {
        const c = clipFor(yoldasKey(l), lang, fill(v[lang], undefined, lang));
        if (c) preloadQ.push(c.url);
      }
    }
    for (const key of ['yoldas', 'yoldas_b'])
      for (const hash of Object.keys(manifest.clips[lang]?.[key] ?? {})) preloadQ.push(audioUrl(`voice/${lang}/${key}/${clipName(hash, lang, key, '', manifest.bleep, settings.swearFilter)}.mp3`));
    pump();
  }

  function loadManifest() {
    manifestAt = performance.now();
    fetchVoiceManifest()
      .then((m: Manifest | null) => {
        if (!m) return;
        manifest = m;
        startPreload();
      })
      .catch(() => console.info('[voice] no clip manifest, speechSynthesis only'));
  }
  loadManifest();

  function logFallback(req: Request, speaker: string, text: string, reason: Fallback) {
    const k = `${speaker}|${text}`;
    if (logged.has(k)) return;
    logged.add(k);
    console.info('[voice] tts fallback', { id: req.id ?? text, speaker, reason });
  }

  prefetchHook = (id, params, persona) => {
    const l = LINES[id];
    const lang = getLang();
    const key = persona === 'b' ? 'yoldas_b' : yoldasKey(l);
    for (const v of [l.text, ...(l.variants ?? [])]) {
      const c = clipFor(key, lang, fill(v[lang], params, lang));
      if (c && unlocked) clipBuffer(c.url);
      else if (c) fetchBytes(c.url);
    }
  };

  function speakerKey(req: Request, yoldas: boolean, speaker: Speaker | undefined): string {
    if (yoldas) return req.opts.persona === 'b' ? 'yoldas_b' : yoldasKey(req.id ? LINES[req.id] : speaker);
    const s = speaker!;
    if (s.voiceKey) return s.voiceKey;
    if (s.kind === 'mechanic') return 'mechanic';
    const label = s.label.en.replace(/^📞\s*/u, '');
    return manifest?.labels[label] ?? (s.kind === 'customer' ? 'customer_m' : s.kind);
  }

  function clipFor(key: string, lang: Lang, text: string): Clip | null {
    const hash = clipHash(key, lang, text);
    const dur = manifest?.clips[lang]?.[key]?.[hash];
    if (dur === undefined) return null;
    const file = clipName(hash, lang, key, text, manifest?.bleep, settings.swearFilter);
    if (!file) return null;
    return { key, url: audioUrl(`voice/${lang}/${key}/${file}.mp3`), dur, stop: null, startedAt: 0, offset: 0 };
  }

  function missReason(lang: Lang): Fallback {
    if (manifest && !manifest.clips[lang]) return 'no-lang-clips';
    if (performance.now() - manifestAt > MANIFEST_RETRY_MS) loadManifest(); // the page may predate new clips
    return manifest ? 'no-clip' : 'no-manifest';
  }

  // YOLDAŞ's system voice: one known to be female, else one of unknown gender, else (pitched up) any.
  function pick(lang: Lang): SpeechSynthesisVoice | null {
    const list = (synth?.getVoices() ?? []).filter((v) => v.lang.toLowerCase().startsWith(lang));
    const best = (vs: SpeechSynthesisVoice[]) =>
      vs.find((v) => /natural|online/i.test(v.name)) ?? vs.find((v) => /google/i.test(v.name)) ?? vs[0];
    const female = list.filter((v) => FEMALE.test(v.name) && !MALE.test(v.name));
    const unknown = list.filter((v) => !FEMALE.test(v.name) && !MALE.test(v.name));
    const v = best(female) ?? best(unknown) ?? best(list) ?? null;
    yoldasMale[lang] = v !== null && MALE.test(v.name) && !FEMALE.test(v.name);
    if (yoldasMale[lang]) console.info(`[voice] no female "${lang}" speech voice, YOLDAŞ uses ${v!.name} pitched up`);
    return v;
  }

  function loadVoices() {
    picked.en = pick('en');
    picked.tr = pick('tr');
    for (const l of ['en', 'tr'] as const) {
      const p = picked[l];
      const rest = (synth?.getVoices() ?? []).filter((v) => v !== p && v.lang.toLowerCase().startsWith(l));
      ranked[l] = p ? [p, ...rest] : rest;
    }
  }

  if (synth) {
    loadVoices();
    synth.addEventListener('voiceschanged', loadVoices);
    // Muting the voice cuts a system-voice line mid-sentence too (its volume is fixed once it starts).
    onSettingsChange(() => ttsVolume() === 0 && synth.cancel());
  }

  // Chrome rejects speak() before a user gesture: the line is shown as a subtitle and spoken on the first key/click.
  function unlock() {
    if (unlocked) return;
    unlocked = true;
    window.removeEventListener('keydown', unlock, true);
    window.removeEventListener('pointerdown', unlock, true);
    const p = pendingNav;
    pendingNav = null;
    if (p && cur?.token === p.token && performance.now() - p.at < PENDING_MAX_MS && !paused) play(p);
    startPreload();
  }
  window.addEventListener('keydown', unlock, true);
  window.addEventListener('pointerdown', unlock, true);

  // rank > 0: another system voice of the language for a character, where the OS has several.
  function voiceFor(lang: Lang, rank = 0): SpeechSynthesisVoice | null {
    // Turkish has recorded clips: a line without one stays a subtitle rather than a robot voice.
    if (!synth || lang === 'tr') return null;
    if (!picked[lang]) loadVoices();
    const v = ranked[lang][rank] ?? picked[lang];
    if (!v && !warned.has(lang)) {
      warned.add(lang);
      console.info(`[voice] no "${lang}" speech voice available, subtitles only`);
    }
    return v;
  }

  // *Emphasis* markers are stripped everywhere (the HUD shows plain text). A name ending in "." before the
  // template's own "." would read "Apt..".
  // Numbers are formatted for the language the line is spoken in ("37,2" in Turkish only).
  function fill(text: string, params: Record<string, string | number> | undefined, lang: Lang): string {
    if (params) for (const [k, v] of Object.entries(params)) text = text.replaceAll(`{${k}}`, typeof v === 'number' ? distText(v, lang) : v);
    return text.replaceAll('*', '').replace(/(^|[^.])\.\.(?!\.)/g, '$1.');
  }

  const usedAt = new Map<string, number>(); // text of a RESTED line -> clock it was last said
  const fresh = (id: LineId, text: string) => !RESTED.test(id) || clock - (usedAt.get(text) ?? -Infinity) >= REST;

  const live = (q: Request) => !q.valid || q.valid();

  // Seconds it takes to say a text: its clip's length, else the reading time.
  const seconds = (key: string, lang: Lang, text: string) => clipFor(key, lang, text)?.dur ?? Math.max(1, text.length / READ_CHARS_PER_S);

  function shortest(q: Request): number {
    if (q.length !== null) return q.length;
    const { lang } = q;
    if (q.free) q.length = seconds(speakerKey(q, q.yoldas, q.free.o.speaker), lang, fill(q.free.text[lang], q.free.o.params, lang));
    else {
      const line = LINES[q.id!];
      const key = speakerKey(q, true, undefined);
      const takes = [line.text, ...(line.variants ?? [])].map((v) => fill(v[lang], q.opts.params, lang)).filter((x) => fresh(q.id!, x));
      const voiced = takes.filter((x) => clipFor(key, lang, x));
      q.length = Math.min(...(voiced.length ? voiced : takes).map((x) => seconds(key, lang, x)));
    }
    return q.length;
  }

  const fits = (q: Request) => q.beat || room === Infinity || shortest(q) - (q.tier === 'critical' ? q.wait * CRITICAL_SQUEEZE : 0) <= room;

  function maxWait(q: Request): number {
    if (q.tier === 'nav') return q.valid ? Infinity : NAV_TTL;
    if (q.tier === 'critical') return q.ttl || CRITICAL_TTL;
    if (q.tier === 'chatter') return q.ttl || CHATTER_TTL;
    return q.ttl || REACT_TTL;
  }

  // Share of the last TALK_WINDOW seconds that was speech.
  function talkShare(): number {
    const from = clock - TALK_WINDOW;
    talk = talk.filter((t) => t.b > from);
    let s = 0;
    for (const t of talk) s += Math.min(t.b, clock) - Math.max(t.a, from);
    return s / TALK_WINDOW;
  }

  // YOLDAŞ's own reactions and all chatter count against the cap; passengers' reactions and calls do not.
  const capped = (q: Request) => q.tier === 'chatter' || (q.tier === 'react' && q.yoldas);

  function endLine(p: Playing) {
    if (!p.done) {
      p.done = true;
      p.doneAge = p.age;
    }
    p.talk.b = Math.min(p.talk.b, clock);
    quietSince = clock;
  }

  // A line that ends on its own hands the slot straight to its merged second half (SayOptions.then); a cut one does not.
  function finish(p: Playing) {
    endLine(p);
    const then = p.req.opts.then;
    if (!then || held || !live(p.req) || pending.some((q) => q.tier === 'nav')) return;
    submit(request(then, { priority: 'nav', valid: p.req.valid ?? undefined, persona: p.req.opts.persona }));
    noGap = true;
  }

  // Stops the line now playing; the subtitle goes with it.
  function cut(p: Playing) {
    token++;
    stopAudio();
    endLine(p);
    cur = null;
  }

  // A nav line takes the slot. A critical line that had barely started is said again afterwards; a YOLDAŞ line
  // already under way ends with a cut-in phrase (time permitting), so the cut sounds like her and not a glitch.
  function interrupt(p: Playing) {
    if (p.req.critical && p.age < p.readTime * REPLAY_BEFORE) pending.unshift({ ...p.req, wait: 0 });
    const midLine = p.req.yoldas && p.age >= CUT_IN_AFTER && (turnEta === null || turnEta >= CUT_IN_ETA);
    cut(p);
    noGap = true;
    const cutIn: LineId = moodLevel === 3 ? 'cut_in_3' : moodLevel === 2 ? 'cut_in_2' : 'cut_in';
    if (midLine) play({ ...request(cutIn, {}), tier: 'cut', lang: p.req.lang });
    else schedule();
  }

  function schedule() {
    if (paused) return;
    pending = pending.filter((q) => live(q) && q.wait <= maxWait(q));
    const nav = pending.find((q) => q.tier === 'nav') ?? null; // submit keeps only the latest
    const p = cur && !cur.done ? cur : null;
    // A call out of date mid-line (junction passed, route changed) makes way for anything waiting, and stops anyway
    // unless it is nearly done. Everything else that has started is said to the end.
    const left = p ? (p.loadWait >= 0 ? Infinity : p.estimate - p.age) : 0;
    if (p && p.req.tier === 'nav' && !live(p.req) && (pending.length || left > STALE_CUT)) cut(p);
    else if (p) {
      if (!nav || p.req.tier === 'nav' || p.req.tier === 'cut') return;
      const latest = NAV_LATEST - (p.req.tier === 'critical' ? CRITICAL_SPARE : 0);
      if (left > NAV_HOLD && !(turnEta !== null && turnEta - left > latest)) interrupt(p);
      return;
    }
    const share = talkShare();
    const crit = pending.find((q) => q.tier === 'critical' && fits(q));
    const react = pending.find((q) => q.tier === 'react' && (!capped(q) || share < TALK_CAP) && fits(q));
    const calm = !nav && !crit && !react && (turnEta === null || turnEta > CALM_ETA) && share < TALK_CAP;
    const next = nav ?? crit ?? react ?? (calm ? pending.find((q) => q.tier === 'chatter') : undefined);
    if (!next) return;
    // Beats follow each other at the cutscene's own pace (it waits for each to finish).
    if (clock - quietSince < GAP && !(noGap && next === nav) && !next.beat) return;
    noGap = false;
    pending = pending.filter((q) => q !== next);
    play(next);
  }

  function play(req: Request) {
    const { lang } = req;
    const free = req.free?.o;
    const speaker = free?.speaker;
    const yoldas = !speaker || speaker.kind === 'yoldas';
    let text: string;
    let mood: Mood;
    let emoji: string;
    if (req.id) {
      const line = LINES[req.id];
      // The Merge persona's voice only has the first take of the plain directions.
      const key = speakerKey(req, true, undefined);
      const as = (v: L10n) => fill(v[lang], req.opts.params, lang);
      const words = req.opts.persona === 'b' && req.id.startsWith('dir_') ? line.text
        : req.opts.take !== undefined ? [line.text, ...(line.variants ?? [])][req.opts.take]
        : lineText(req.id, req.opts.ctx, (v) => !!clipFor(key, lang, as(v)), (v) => fresh(req.id!, as(v)) && (req.tier === 'nav' || seconds(key, lang, as(v)) <= Math.max(room, shortest(req))));
      text = fill(words[lang], req.opts.params, lang);
      if (RESTED.test(req.id)) usedAt.set(text, clock);
      mood = line.mood;
      emoji = line.emoji;
    } else {
      text = fill(req.free!.text[lang], free?.params, lang);
      mood = yoldas ? (free?.mood ?? 'neutral') : 'neutral';
      emoji = free?.emoji ?? '…';
    }
    const muted = mods.silent && yoldas; // Silent Mode mutes only YOLDAŞ
    if (cur && !cur.done) endLine(cur);
    token++;
    stopAudio();

    const key = speakerKey(req, yoldas, speaker);
    const shown = settings.swearFilter ? maskSwears(text) : text; // the clip is looked up by the real words
    const clip = !muted && unlocked ? clipFor(key, lang, text) : null;
    const voice = !muted && unlocked && !clip ? voiceFor(lang, speaker?.voiceRank) : null;
    if (!muted && unlocked && !clip) logFallback(req, key, text, missReason(lang));
    const readTime = clip ? clip.dur : Math.max(1, text.length / READ_CHARS_PER_S);
    const rate = free ? (speaker?.rate ?? RATE) : req.opts.hesitant ? HES_RATE : RATE;
    const pitch =
      (free ? (speaker?.pitch ?? PITCH) : req.opts.hesitant ? HES_PITCH : PITCH) + (yoldas && yoldasMale[lang] ? PITCH_UP - PITCH : 0);
    // Free text may come from a slow speaker (the grandpa): its safety-net finish scales with the rate.
    const spoken = free ? Math.max(SUB_MAX - SUB_TAIL, (readTime * RATE) / rate + 1) : SUB_MAX - SUB_TAIL;
    // Subtitle only: a cutscene beat stays up as long as it takes to read, however long (lines in play are capped).
    const silent = (read: number) => (req.beat ? read + 0.5 : Math.min(SUB_MAX - SUB_TAIL, read));
    const p: Playing = {
      sub: {
        text: muted ? emoji : shown,
        mood,
        speaker: yoldas ? undefined : { kind: speaker.kind, label: tx(speaker.label) },
      },
      age: 0,
      done: false,
      doneAge: 0,
      // A clip's age only runs once it starts (startClip sets the real finish); a fallback to speech resets it.
      estimate: clip ? clip.dur + 0.5 : voice ? spoken : silent(readTime),
      readTime,
      req,
      token,
      audible: !!(clip || voice),
      clip,
      tts: null,
      loadWait: -1,
      loadLimit: Math.max(CLIP_WAIT, req.ttl),
      talk: { a: clock, b: Infinity },
    };
    cur = p;
    talk.push(p.talk);
    if (req.topic) topicAt.set(req.topic, clock);
    if (req.topic === 'crash') folded = 0;
    (free ?? req.opts).onPlay?.();
    const end = () => {
      if (cur === p && !p.done) finish(p);
    };

    p.tts = (reason) => {
      logFallback(req, key, text, reason);
      const v = voiceFor(lang, speaker?.voiceRank);
      p.clip = null;
      p.loadWait = -1;
      p.audible = !!(v && synth);
      p.readTime = Math.max(1, text.length / READ_CHARS_PER_S);
      p.estimate = p.age + (p.audible ? spoken : silent(p.readTime));
      if (!v || !synth) return;
      const u = new SpeechSynthesisUtterance(dropMasks(shown));
      u.voice = v;
      u.lang = v.lang;
      u.rate = rate;
      u.pitch = pitch;
      u.volume = ttsVolume() * loudness(p);
      u.onend = end;
      u.onerror = end;
      synth.speak(u);
    };

    if (clip) {
      const entry = clipBuffer(clip.url);
      if (entry.buf) return startClip(p, entry.buf, end);
      // Late: the subtitle waits with it (update() falls back to speech after loadLimit).
      p.loadWait = 0;
      entry.p.then((buf) => {
        if (cur !== p || p.done || p.clip !== clip) return;
        if (!buf) return p.tts!(entry.err === 'fetch' ? 'timeout' : 'decode-error');
        if (!paused) startClip(p, buf, end);
      });
      return;
    }
    if (!voice || !synth) {
      if (!unlocked && !muted && req.tier === 'nav') pendingNav = { ...req, token, at: performance.now() };
      return;
    }
    p.tts('no-clip');
  }

  const loudness = (p: Playing) => (whisper && p.req.yoldas && !p.req.beat ? WHISPER : 1);

  function startClip(p: Playing, buf: AudioBuffer, end: () => void) {
    const c = p.clip!;
    p.loadWait = -1;
    c.stop = playVoiceBuffer(buf, c.offset, end, loudness(p));
    c.startedAt = audioTime();
    // The clip starts now (after any load wait): the subtitle follows its real length.
    p.estimate = p.age + (buf.duration - c.offset) + 0.3;
  }

  // Stops speech and any clip of the current line.
  function stopAudio() {
    synth?.cancel();
    cur?.clip?.stop?.();
    if (cur?.clip) cur.clip.stop = null;
  }

  const betaFlip = (lang: Lang): Lang => (mods.betaVoice && Math.random() < BETA_CHANCE ? (lang === 'en' ? 'tr' : 'en') : lang);

  function tierOf(priority: SayPriority | undefined, critical: boolean): Tier {
    return priority === 'nav' ? 'nav' : critical ? 'critical' : (priority ?? 'react');
  }

  // Priority and topic follow the line asked for; the words may be its take for the current mood.
  function request(asked: LineId, opts: SayOptions): Request {
    const critical = CRITICAL.has(asked) || MUST_HEAR.test(asked);
    return {
      id: moodTake(asked, moodLevel), free: null, opts, critical, tier: tierOf(opts.priority, critical), ttl: opts.ttl ?? 0,
      lang: asked === 'upd_beta' ? getLang() : betaFlip(getLang()), // the line that explains the flips has to be understood
      wait: 0, seq: seq++, valid: opts.valid ?? null, topic: opts.topic ?? topicOf(asked), yoldas: true, length: null, beat: false,
    };
  }

  function say(id: LineId, opts: SayOptions = {}) {
    submit(request(id, opts));
  }

  function textRequest(text: L10n, o: SayTextOptions, beat: boolean): Request {
    const s = o.speaker;
    const yoldas = !s || s.kind === 'yoldas';
    const lang = yoldas ? betaFlip(s?.lang ?? getLang()) : (s.lang ?? getLang());
    const opts: SayOptions = { priority: o.priority, params: o.params };
    const critical = beat || !!o.critical;
    return {
      id: null, free: { text, o }, opts, critical, tier: tierOf(o.priority, critical), ttl: o.ttl ?? 0, lang,
      wait: 0, seq: seq++, valid: o.valid ?? null, topic: o.topic ?? null, yoldas, length: null, beat,
    };
  }

  // Same slot and rules as say(). The Beta Voice language flip only applies to YOLDAŞ.
  function sayText(text: L10n, o: SayTextOptions = {}) {
    submit(textRequest(text, o, false));
  }

  // Nothing plays from here: update() picks the next line, after this frame's events (a delivery's new target
  // has already made the old commands invalid by then).
  function submit(req: Request) {
    if (held !== req.beat) return;
    if (req.id && RESTED.test(req.id) && shortest(req) === Infinity) return; // all of its takes are resting
    if (paused && req.tier !== 'nav' && !req.critical) return;
    if (clock < settleUntil && !resumeOpen && req.yoldas && req.tier !== 'nav' && !req.critical) return;
    if (req.tier === 'nav') pending = pending.filter((q) => q.tier !== 'nav'); // only the latest command counts
    if (req.tier === 'react' && req.topic) {
      const at = topicAt.get(req.topic);
      if (at !== undefined && clock - at < BURST) {
        // Folded into the line on it that just started; a real pile-up gets its own line instead.
        if (req.topic === 'crash' && ++folded === BURST_LINE_AT) burst();
        return;
      }
      pending = pending.filter((q) => !(q.tier === 'react' && q.topic === req.topic));
    }
    pending.push(req);
  }

  // Several crashes in a few seconds: re_crash_burst follows the crash line playing, in place of those still waiting.
  function burst() {
    if (cur && !cur.done && cur.req.id?.startsWith('re_crash_burst')) return;
    pending = pending.filter((q) => q.topic !== 'crash' || q.tier !== 'react');
    pending.push(request('re_crash_burst', { ttl: REACT_TTL + 1 }));
  }

  return {
    say,
    sayText,
    current: () => (cur && cur.loadWait < 0 ? cur.sub : null),
    setModifiers(m) {
      mods = m;
    },
    setPaused(p) {
      if (p === paused) return;
      paused = p;
      const c = cur && !cur.done ? cur.clip : null;
      if (p) {
        synth?.pause();
        // A clip cannot pause: stop it and restart from the same point on resume.
        if (c?.stop) {
          c.stop();
          c.stop = null;
          c.offset += audioTime() - c.startedAt;
        }
        pending = pending.filter((q) => q.tier === 'nav' || q.critical);
      } else {
        synth?.resume();
        // Still loading: the pending load starts it.
        const buf = c && !c.stop ? clipBuffer(c.url).buf : null;
        if (buf) {
          const line = cur!;
          startClip(line, buf, () => {
            if (cur === line && !line.done) finish(line);
          });
        }
      }
    },
    drop(id) {
      pending = pending.filter((q) => q.id !== id);
    },
    flush() {
      if (cur && !cur.done) cut(cur);
      cur = null;
      pending = pending.filter((q) => q.critical && q.tier !== 'nav');
    },
    // Leaving the shift also ends a hold: the cutscene player sees held() go false and stops.
    stop() {
      if (cur && !cur.done) cut(cur);
      cur = null;
      pending = [];
      pendingNav = null;
      held = false;
    },
    hold(on) {
      if (on) {
        if (cur && !cur.done) cut(cur);
        cur = null;
        pending = [];
        pendingNav = null;
      } else {
        // A skipped beat stops mid-word; a finished one keeps its subtitle for the usual tail.
        if (cur?.req.beat && !cur.done) cut(cur);
        pending = pending.filter((q) => !q.beat);
        if (held) {
          settleUntil = clock + SETTLE;
          resumeOpen = true;
          quietSince = Math.max(quietSince, clock + SETTLE_LEAD - GAP);
        }
      }
      held = on;
    },
    held: () => held,
    sayBeat(text, o) {
      submit(textRequest(text, o, true));
    },
    prefetchBeat(text, o) {
      const req = textRequest(text, o, true);
      const s = o.speaker;
      const c = clipFor(speakerKey(req, !s || s.kind === 'yoldas', s), req.lang, fill(text[req.lang], o.params, req.lang));
      if (c && unlocked) clipBuffer(c.url);
      else if (c) fetchBytes(c.url);
    },
    speaking: () => !!cur && cur.req.beat && !cur.done,
    beatSeconds(text, o) {
      const req = textRequest(text, o, true);
      const s = o.speaker;
      return clipFor(speakerKey(req, !s || s.kind === 'yoldas', s), req.lang, fill(text[req.lang], o.params, req.lang))?.dur ?? null;
    },
    paused: () => paused,
    update(dt) {
      // A cutscene keeps the music down between its beats too.
      setMusicDuck(!paused && (held || (!!cur && !cur.done && cur.audible)));
      resumeOpen = false;
      if (paused) return;
      clock += dt;
      for (const q of pending) q.wait += dt;
      const p = cur;
      if (p && p.loadWait >= 0) {
        p.loadWait += dt;
        if (p.loadWait >= p.loadLimit) p.tts!('timeout');
      } else if (p) {
        p.age += dt;
        if (!p.done && p.age >= p.estimate) finish(p);
        if (p.done && p.age >= Math.max(SUB_MIN, p.doneAge + SUB_TAIL)) cur = null;
      }
      schedule();
      room = Infinity; // told anew every frame of driving; menus have no next call
    },
    turnAhead(eta, talkRoom = Infinity) {
      turnEta = eta;
      room = talkRoom;
    },
    left() {
      const p = cur && !cur.done ? cur : null;
      if (!p || p.req.tier === 'nav' || p.req.tier === 'cut') return 0;
      return Math.max(0, (p.loadWait >= 0 ? p.readTime : p.estimate - p.age) - (p.req.tier === 'critical' ? CRITICAL_SPARE : 0));
    },
    setWhisper(on) {
      whisper = on;
    },
    setMood(level) {
      moodLevel = level;
    },
  };
}
