// Imports clips generated outside gen-voice.mjs (the ElevenLabs MCP flows, half price) from the account's TTS history,
// and makes the bleeped copy (<hash>.b.mp3) of every clip with a swear word in it.
//
//   node --env-file=.env tools/audio/gen-voice.mjs --dry --list missing.json        what to generate (request text per speaker)
//   ...generate one speaker's request texts in a flow (mp3_44100_64, the speaker's voice)...
//   node --env-file=.env tools/audio/import-clips.mjs --list missing.json --speaker yoldas --since <unix s> [--wait 64]
//   node --env-file=.env tools/audio/gen-voice.mjs --manifest
//
// History items keep no text or voice, only the character alignment, so a clip is matched by the request text it
// spells; one speaker per run (driver lines share their text across voices), from items newer than --since.
// --stability S takes only items made with that stability: give each voice's flow node its own value (±0.01 of
// voices.json) and speakers that share lines can be generated at the same time.
// --wait N (or all) polls, up to an hour, until N clips of the speaker are matched. --bleep-only 1 rebuilds every bleeped copy from the saved alignments.
import { execFileSync } from 'node:child_process';
import { existsSync, mkdirSync, readdirSync, readFileSync, rmSync, writeFileSync } from 'node:fs';
import { dirname, resolve } from 'node:path';
import { CONFIG, FFMPEG, PUBLIC_AUDIO, ROOT, api, arg } from './lib.mjs';
import { hasSwear, swearRanges } from '../../src/game/swears.ts';

const BEEP_HZ = 1000;
const BEEP_GAIN = 0.25;
// s around a swear word. The saved timings lag behind the sound, by up to 0.2 s where a word starts (measured on every "s"), so
// with less its first consonant is heard before the tone.
const LEAD = 0.22;
const TAIL = 0.14;
const WORD_TAIL = 0.3; // s: a word's end when no character follows it
const ALIGN_DIR = resolve(ROOT, 'assets/raw/voice/alignment'); // saved timings, so bleeps can be rebuilt

const norm = (s) => s.normalize('NFC').replace(/\s+/g, ' ').trim();

// Ids of items newer than `since` not handled yet (the list leaves out alignments, so each is read on its own).
const seen = new Set();
async function history(since) {
  const out = [];
  let after;
  for (;;) {
    const q = new URLSearchParams({ page_size: '100', ...(after ? { start_after_history_item_id: after } : {}) });
    const j = await (await api(`/v1/history?${q}`)).json();
    for (const h of j.history)
      if (h.date_unix >= since && !seen.has(h.history_item_id)) out.push(h.history_item_id);
    if (!j.has_more || j.history.at(-1).date_unix < since) return out;
    after = j.last_history_item_id;
  }
}

// Swear word spans in seconds: from its first character's start (or the clip's, when it opens the line) to the start of the
// character after it.
function bleepSpans(request, align) {
  const starts = align.character_start_times_seconds;
  const opens = (a) => !request.slice(0, a).replace(/^\[.*?\]/, '').trim();
  return swearRanges(request).map(([a, b]) => [
    opens(a) ? 0 : Math.max(0, starts[a] - LEAD),
    (b < starts.length ? starts[b] : starts[b - 1] + WORD_TAIL) + TAIL,
  ]);
}

function bleep(file, spans) {
  const on = spans.map(([a, b]) => `between(t,${a.toFixed(3)},${b.toFixed(3)})`).join('+');
  const filter = `[0:a]volume=0:enable='${on}'[v];sine=f=${BEEP_HZ}:sample_rate=44100,volume=${BEEP_GAIN},volume=0:enable='not(${on})'[s];[v][s]amix=inputs=2:duration=first:normalize=0`;
  execFileSync(FFMPEG, ['-y', '-v', 'error', '-i', file, '-filter_complex', filter, '-ac', '1', '-ar', '44100', '-b:a', '64k', file.replace(/\.mp3$/, '.b.mp3')]);
}

const alignFile = (file) => resolve(ALIGN_DIR, file.split(/[\\/]/).slice(-2).join('_').replace(/\.mp3$/, '.json'));

if (arg('bleep-only')) {
  let n = 0;
  for (const name of readdirSync(ALIGN_DIR)) {
    const [, by, hash] = name.match(/^(.+)_(\w+)\.json$/);
    const file = resolve(PUBLIC_AUDIO, 'voice/tr', by, `${hash}.mp3`); // only the Turkish voices swear
    const align = JSON.parse(readFileSync(resolve(ALIGN_DIR, name), 'utf8'));
    const spans = bleepSpans(align.characters.join(''), align);
    if (!spans.length || !existsSync(file)) continue;
    bleep(file, spans);
    n++;
  }
  console.log(`bleeped ${n}`);
  process.exit(0);
}

const list = JSON.parse(readFileSync(arg('list'), 'utf8'));

const speaker = arg('speaker');
const since = +arg('since');
const todo = new Map(list.filter((it) => it.speaker === speaker && !existsSync(it.file)).map((it) => [norm(it.request), it]));
const stability = arg('stability') === undefined ? undefined : +arg('stability');
const want = arg('wait') === 'all' ? todo.size : +arg('wait', 0);
let got = 0;
let bleeped = 0;
// A poll that fails on the network (DNS hiccups over an hour of polling) just waits for the next one.
async function poll() {
  for (const id of await history(since)) {
    const h = await (await api(`/v1/history/${id}`)).json();
    const align = h.alignments?.alignment;
    const it = align && todo.get(norm(align.characters.join('')));
    if (!it || (stability !== undefined && Math.abs((h.settings?.stability ?? -1) - stability) > 0.001)) {
      seen.add(id);
      continue;
    }
    const bytes = Buffer.from(await (await api(`/v1/history/${h.history_item_id}/audio`)).arrayBuffer());
    // Flows only give 128 kbps stereo; the game's clips are mp3_44100_64 mono (voices.json format).
    mkdirSync(dirname(it.file), { recursive: true });
    const src = it.file.replace(/\.mp3$/, '.src.mp3');
    writeFileSync(src, bytes);
    const pitch = CONFIG.speakers[speaker].pitch;
    const up = pitch ? ['-af', `aresample=44100,asetrate=${44100 * pitch},aresample=44100`] : []; // faster too: it is a parrot
    execFileSync(FFMPEG, ['-y', '-v', 'error', '-i', src, ...up, '-ac', '1', '-ar', '44100', '-b:a', '64k', it.file]);
    rmSync(src);
    todo.delete(norm(it.request));
    seen.add(id);
    got++;
    if (hasSwear(it.text)) {
      mkdirSync(ALIGN_DIR, { recursive: true });
      writeFileSync(alignFile(it.file), JSON.stringify(align));
      bleep(it.file, bleepSpans(it.request, align));
      bleeped++;
    }
  }
}
for (let tries = 0; ; tries++) {
  try {
    await poll();
  } catch (e) {
    console.warn(`poll failed, retrying: ${e.message}`);
  }
  if (!want || got >= want || tries >= 240) break;
  await new Promise((r) => setTimeout(r, 15000));
}
console.log(`${speaker}: imported ${got}, bleeped ${bleeped}, still missing ${todo.size}`);
