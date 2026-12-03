import type { L10n, Lang, LineId, Mood, SayOptions, SayPriority, SayTextOptions, ShiftModifiers, Speaker, Subtitle, Voice } from './types';
import { BASE_MODIFIERS } from './types';
import { getLang, tx } from './lang';
import { LINES, lineText } from './lines';
import { audioTime, audioUrl, decodeBuffer, playVoiceBuffer, setMusicDuck } from '../audio';

const RATE = 1.05;
const PITCH = 1.1;
const HES_RATE = 0.8;
const HES_PITCH = 1.0;
const SUB_MIN = 2.5;
const SUB_MAX = 7;
const SUB_TAIL = 1.2;
const BETA_CHANCE = 0.3;
const READ_CHARS_PER_S = 14; // how long a line "plays" when it is only a subtitle
const PENDING_MAX_MS = 10000; // a nav line older than this is not replayed on the first gesture
const QUEUE_MAX = 4;
const STALE_REACT = 4; // s a minor react line may wait in the queue before it is out of date and dropped
// A nav line waits for the reaction that is playing: a short one (shorter than SHORT_LINE) to its end, up to
// SHORT_MAX_WAIT, a longer one for NAV_MAX_WAIT before it is cut off.
const NAV_MAX_WAIT = 2;
const SHORT_LINE = 2.5;
const SHORT_MAX_WAIT = 4;
const REPLAY_BEFORE = 0.5; // a cut critical line is replayed if less than this share of it had played
// A late clip holds its subtitle back this long (or for the line's ttl, if longer) before speechSynthesis takes over.
const CLIP_WAIT = 1.5;
const CLIP_CACHE = 64; // decoded clips kept (LRU); compressed bytes are all kept (YOLDAŞ files are ~15 KB)
const PRELOAD_FIRST = /^(ftue_|dir_|shift_start|shift_board)/; // fetched before the rest of YOLDAŞ
const PRELOAD_PARALLEL = 4;
const MANIFEST_RETRY_MS = 20000; // a clip miss re-reads the manifest at most this often (clips generated meanwhile)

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
}

// Must stay identical to clipHash() in tools/audio/lib.mjs.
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

// Lines the player must hear in full: queued behind anything, never dropped, cut only by a nav line that
// waited NAV_MAX_WAIT (and then replayed if it had barely started).
const CRITICAL = new Set<LineId>([
  'shift_start', 'shift_board', 'shift_update', 'shift_evening', 'shift_end',
  're_tip', 're_five_star', 're_two_star', 're_one_star', 're_cake_ruined', 're_picked_up', 're_cancel', 're_suspended', 're_towed',
  're_crash_mine', 're_dead_end', 're_combo',
  'ftue_1', 'ftue_3', 'ftue_hint_tells', 'ftue_pickup', 'ftue_hired',
  'upd_reverse', 'upd_sponsored', 'upd_silent', 'upd_honesty', 'upd_rhyme', 'upd_beta', 'upd_ai', 'upd_speedrun', 'upd_offline',
  'upd_drift', 'upd_passenger', 'upd_traffic',
]);

interface Request {
  id: LineId | null; // null = free text (sayText)
  free: { text: L10n; o: SayTextOptions } | null;
  opts: SayOptions;
  critical: boolean; // CRITICAL line or sayText({ critical: true })
  ttl: number; // s it may wait queued through nav cuts; 0 = default rules
  lang: Lang;
  wait: number; // s spent queued
  seq: number; // order of say() calls
}

interface Playing {
  sub: Subtitle;
  priority: SayPriority;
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
}

interface ClipEntry {
  buf: AudioBuffer | null;
  p: Promise<AudioBuffer | null>;
  err: 'fetch' | 'decode' | null;
}

export function createVoice(): Voice {
  const synth = typeof speechSynthesis !== 'undefined' ? speechSynthesis : null;
  const picked: Record<Lang, SpeechSynthesisVoice | null> = { en: null, tr: null };
  const ranked: Record<Lang, SpeechSynthesisVoice[]> = { en: [], tr: [] }; // picked first, then the other voices
  const warned = new Set<Lang>();

  let mods: ShiftModifiers = BASE_MODIFIERS;
  let paused = false;
  let unlocked = false;
  let cur: Playing | null = null;
  let queue: Request[] = []; // react lines waiting for the current line to finish
  let navWaiting: Request | null = null; // nav line waiting for a critical line
  let resumeNav: Request | null = null; // nav said while paused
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
      b = fetch(url)
        .then((r) => (r.ok ? r.arrayBuffer() : null))
        .catch(() => null);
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

  // After the first gesture: every YOLDAŞ clip of the current language, FTUE and directions first. Parameterised
  // lines (re_picked_up per dropoff, sponsors…) only exist in the manifest by hash, so the rest comes from there.
  function startPreload() {
    if (preloaded || !unlocked || !manifest) return;
    preloaded = true;
    const lang = getLang();
    for (const id of Object.keys(LINES) as LineId[]) {
      if (!PRELOAD_FIRST.test(id)) continue;
      const l = LINES[id];
      for (const v of [l.text, ...(l.variants ?? [])]) {
        const c = clipFor(yoldasKey(l), lang, fill(v[lang]));
        if (c) preloadQ.push(c.url);
      }
    }
    for (const key of ['yoldas', 'yoldas_b'])
      for (const hash of Object.keys(manifest.clips[lang]?.[key] ?? {})) preloadQ.push(audioUrl(`voice/${lang}/${key}/${hash}.mp3`));
    pump();
  }

  function loadManifest() {
    manifestAt = performance.now();
    fetch(audioUrl('voice/manifest.json'), { cache: 'no-cache' })
      .then((r) => (r.ok ? r.json() : null))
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
      const c = clipFor(key, lang, fill(v[lang], params));
      if (c && unlocked) clipBuffer(c.url);
      else if (c) fetchBytes(c.url);
    }
  };

  function speakerKey(req: Request, yoldas: boolean, speaker: Speaker | undefined): string {
    if (yoldas) return req.opts.persona === 'b' ? 'yoldas_b' : yoldasKey(req.id ? LINES[req.id] : speaker);
    const s = speaker!;
    if (s.kind === 'mechanic') return 'mechanic';
    const label = s.label.en.replace(/^📞\s*/u, '');
    return manifest?.labels[label] ?? (s.kind === 'customer' ? 'customer_m' : s.kind);
  }

  function clipFor(key: string, lang: Lang, text: string): Clip | null {
    const hash = clipHash(key, lang, text);
    const dur = manifest?.clips[lang]?.[key]?.[hash];
    if (dur === undefined) return null;
    return { key, url: audioUrl(`voice/${lang}/${key}/${hash}.mp3`), dur, stop: null, startedAt: 0, offset: 0 };
  }

  function missReason(lang: Lang): Fallback {
    if (manifest && !manifest.clips[lang]) return 'no-lang-clips';
    if (performance.now() - manifestAt > MANIFEST_RETRY_MS) loadManifest(); // the page may predate new clips
    return manifest ? 'no-clip' : 'no-manifest';
  }

  function pick(lang: Lang): SpeechSynthesisVoice | null {
    const list = (synth?.getVoices() ?? []).filter((v) => v.lang.toLowerCase().startsWith(lang));
    return list.find((v) => /google/i.test(v.name)) ?? list.find((v) => /natural/i.test(v.name)) ?? list[0] ?? null;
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
    if (!synth) return null;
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
  function fill(text: string, params?: Record<string, string | number>): string {
    if (params) for (const [k, v] of Object.entries(params)) text = text.replaceAll(`{${k}}`, String(v));
    return text.replaceAll('*', '').replace(/(?<!\.)\.\.(?!\.)/g, '.');
  }

  function busy(): boolean {
    return cur !== null && !cur.done;
  }

  const critical = (p: Playing | null) => p !== null && !p.done && p.req.critical;
  const holdsNav = (p: Playing | null) => p !== null && !p.done && p.priority === 'react';
  const navLimit = (p: Playing) => (p.readTime < SHORT_LINE ? SHORT_MAX_WAIT : NAV_MAX_WAIT);

  function finish(p: Playing) {
    p.done = true;
    p.doneAge = p.age;
    next();
  }

  function next() {
    if (paused) return;
    // Critical lines said before the waiting nav line go first ("Order picked up" before the next turn).
    const head = queue[0];
    if (navWaiting && !(head && head.critical && head.seq < navWaiting.seq)) {
      const n = navWaiting;
      navWaiting = null;
      return play(n);
    }
    let q = queue.shift();
    while (q && !q.critical && q.wait > (q.ttl || STALE_REACT)) q = queue.shift();
    if (q) play(q);
  }

  function enqueue(req: Request) {
    if (queue.length >= QUEUE_MAX) {
      const minor = queue.findIndex((q) => !q.critical);
      if (minor >= 0) queue.splice(minor, 1);
      else if (!req.critical) return;
      else queue.shift();
    }
    queue.push(req);
  }

  // Nav cuts the current line; a critical one that had barely started goes back to the front of the queue.
  function preemptWithNav(req: Request) {
    const c = cur;
    if (c && critical(c) && c.age < c.readTime * REPLAY_BEFORE) queue.unshift({ ...c.req, wait: 0 });
    play(req);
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
      text = fill(lineText(req.id)[lang], req.opts.params);
      mood = line.mood;
      emoji = line.emoji;
    } else {
      text = fill(req.free!.text[lang], free?.params);
      mood = yoldas ? (free?.mood ?? 'neutral') : 'neutral';
      emoji = free?.emoji ?? '…';
    }
    const muted = mods.silent && yoldas; // Silent Mode mutes only YOLDAŞ
    const priority = req.opts.priority ?? 'react';
    token++;
    stopAudio();
    if (navWaiting) navWaiting.wait = 0; // its wait limit applies to the line now playing
    // Minor lines from before a command ("Recalculating…") are out of date once it is spoken.
    if (priority === 'nav') queue = queue.filter((q) => q.critical || q.seq > req.seq || q.wait < q.ttl);

    const key = speakerKey(req, yoldas, speaker);
    const clip = !muted && unlocked ? clipFor(key, lang, text) : null;
    const voice = !muted && unlocked && !clip ? voiceFor(lang, speaker?.voiceRank) : null;
    if (!muted && unlocked && !clip) logFallback(req, key, text, missReason(lang));
    const readTime = clip ? clip.dur : Math.max(1, text.length / READ_CHARS_PER_S);
    const rate = free ? (speaker?.rate ?? RATE) : req.opts.hesitant ? HES_RATE : RATE;
    const pitch = free ? (speaker?.pitch ?? PITCH) : req.opts.hesitant ? HES_PITCH : PITCH;
    // Free text may come from a slow speaker (the grandpa): its safety-net finish scales with the rate.
    const spoken = free ? Math.max(SUB_MAX - SUB_TAIL, (readTime * RATE) / rate + 1) : SUB_MAX - SUB_TAIL;
    const p: Playing = {
      sub: {
        text: muted ? emoji : text,
        mood,
        speaker: yoldas ? undefined : { kind: speaker.kind, label: tx(speaker.label) },
      },
      priority,
      age: 0,
      done: false,
      doneAge: 0,
      // A clip's age only runs once it starts (startClip sets the real finish); a fallback to speech resets it.
      estimate: clip ? clip.dur + 0.5 : voice ? spoken : Math.min(SUB_MAX - SUB_TAIL, readTime),
      readTime,
      req,
      token,
      audible: !!(clip || voice),
      clip,
      tts: null,
      loadWait: -1,
      loadLimit: Math.max(CLIP_WAIT, req.ttl),
    };
    cur = p;
    free?.onPlay?.();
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
      p.estimate = p.age + (p.audible ? spoken : Math.min(SUB_MAX - SUB_TAIL, p.readTime));
      if (!v || !synth) return;
      const u = new SpeechSynthesisUtterance(text);
      u.voice = v;
      u.lang = v.lang;
      u.rate = rate;
      u.pitch = pitch;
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
      if (!unlocked && !muted && priority === 'nav') pendingNav = { ...req, token, at: performance.now() };
      return;
    }
    p.tts('no-clip');
  }

  function startClip(p: Playing, buf: AudioBuffer, end: () => void) {
    const c = p.clip!;
    p.loadWait = -1;
    c.stop = playVoiceBuffer(buf, c.offset, end);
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

  function say(id: LineId, opts: SayOptions = {}) {
    submit({ id, free: null, opts, critical: CRITICAL.has(id), ttl: opts.ttl ?? 0, lang: betaFlip(getLang()), wait: 0, seq: seq++ });
  }

  // Same queue and rules as say(). The Beta Voice language flip only applies to YOLDAŞ.
  function sayText(text: L10n, o: SayTextOptions = {}) {
    const s = o.speaker;
    const lang = s && s.kind !== 'yoldas' ? (s.lang ?? getLang()) : betaFlip(s?.lang ?? getLang());
    const opts: SayOptions = { priority: o.priority, params: o.params };
    submit({ id: null, free: { text, o }, opts, critical: !!o.critical, ttl: o.ttl ?? 0, lang, wait: 0, seq: seq++ });
  }

  function submit(req: Request) {
    const priority = req.opts.priority ?? 'react';
    if (paused) {
      if (priority === 'nav') resumeNav = req;
      else if (req.critical) enqueue(req);
      return;
    }
    if (priority === 'nav') {
      // A newer command replaces a waiting one; nav never waits behind chatter.
      if (holdsNav(cur)) navWaiting = req;
      else play(req);
      return;
    }
    if (priority === 'chatter') {
      if (!busy() && !queue.length && !navWaiting) play(req);
      return;
    }
    if (busy() && cur?.priority !== 'chatter') return enqueue(req);
    if (busy() || !queue.length) return play(req); // idle, or only chatter playing
    enqueue(req);
    next();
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
        if (resumeNav) {
          const r = resumeNav;
          resumeNav = null;
          if (r.id) say(r.id, r.opts);
          else if (r.free) sayText(r.free.text, r.free.o);
        } else if (!busy()) next();
      }
    },
    drop(id) {
      queue = queue.filter((q) => q.id !== id);
    },
    flush() {
      token++;
      stopAudio();
      cur = null;
      queue = queue.filter((q) => q.critical);
      navWaiting = null;
    },
    stop() {
      token++;
      stopAudio();
      cur = null;
      queue = [];
      navWaiting = null;
      resumeNav = null;
      pendingNav = null;
    },
    update(dt) {
      setMusicDuck(!paused && !!cur && !cur.done && cur.audible);
      if (paused) return;
      for (const q of queue) q.wait += dt;
      if (navWaiting) {
        navWaiting.wait += dt;
        if (!cur || !holdsNav(cur) || navWaiting.wait >= navLimit(cur)) {
          const n = navWaiting;
          navWaiting = null;
          preemptWithNav(n);
        }
      }
      if (!cur) return;
      const p = cur;
      if (p.loadWait >= 0) {
        p.loadWait += dt;
        if (p.loadWait >= p.loadLimit) p.tts!('timeout');
        return;
      }
      p.age += dt;
      if (!p.done && p.age >= p.estimate) finish(p);
      if (cur === p && p.done && p.age >= Math.max(SUB_MIN, p.doneAge + SUB_TAIL)) cur = null;
    },
  };
}
