// Generates missing voice clips with ElevenLabs TTS and rewrites public/audio/voice/manifest.json.
// Idempotent and resumable: a clip is a file named by the hash of (speaker, lang, spoken text), so finished
// clips are skipped and edited lines simply become new missing clips.
//
//   node --env-file=.env tools/audio/gen-voice.mjs --dry              counts per tier, nothing generated
//   node --env-file=.env tools/audio/gen-voice.mjs --tier 2 --limit 50
//   options: --tier N (highest tier to generate), --only N (just tier N), --limit N (clips), --headroom 0.2 (share of the monthly
//            quota left untouched), --s6 (only the S6 mission lines, in group order), --group N (only S6 group N)
//            quota left untouched), --manifest (only rebuild the manifest), --prune (delete clips no line uses),
//            --list file.json (write the missing clips with their request text and target file, for generating them
//            elsewhere, e.g. the ElevenLabs MCP; import the mp3s with import-clips.mjs)
import { existsSync, mkdirSync, readdirSync, readFileSync, rmSync, writeFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { S6_GROUPS, TIERS, collect } from './collect.mjs';
import { CONFIG, PUBLIC_AUDIO, api, arg, clipHash, duration, quota } from './lib.mjs';

const VOICE_DIR = resolve(PUBLIC_AUDIO, 'voice');
const MANIFEST = resolve(VOICE_DIR, 'manifest.json');
const fileOf = (it) => resolve(VOICE_DIR, it.lang, it.speaker, `${it.hash}.mp3`);

function requestText(it) {
  const sp = CONFIG.speakers[it.speaker];
  const tag = sp.tag ?? (sp.moodTags && it.mood ? CONFIG.moodTags[it.mood] : undefined);
  return tag ? `${tag} ${it.text}` : it.text;
}

async function tts(it) {
  const sp = CONFIG.speakers[it.speaker];
  const body = {
    text: requestText(it),
    model_id: CONFIG.model,
    language_code: it.lang,
    voice_settings: { stability: it.hesitant ? Math.min(sp.stability, 0.3) : sp.stability, similarity_boost: sp.similarity },
  };
  const r = await api(`/v1/text-to-speech/${sp.voice}?output_format=${CONFIG.format}`, { method: 'POST', body: JSON.stringify(body) });
  return Buffer.from(await r.arrayBuffer());
}

function writeManifest(items, labels) {
  const old = existsSync(MANIFEST) ? JSON.parse(readFileSync(MANIFEST, 'utf8')) : {};
  const clips = {};
  let n = 0;
  for (const it of items) {
    const f = fileOf(it);
    if (!existsSync(f)) continue;
    const prev = old.clips?.[it.lang]?.[it.speaker]?.[it.hash];
    ((clips[it.lang] ??= {})[it.speaker] ??= {})[it.hash] = prev ?? duration(f);
    n++;
  }
  // Bleeped copies (tools/audio/bleep.mjs) sit next to their clip as <hash>.b.mp3.
  const bleep = {};
  for (const [lang, bySpeaker] of Object.entries(clips))
    for (const [speaker, hashes] of Object.entries(bySpeaker)) {
      const b = Object.keys(hashes).filter((h) => existsSync(resolve(VOICE_DIR, lang, speaker, `${h}.b.mp3`)));
      if (b.length) (bleep[lang] ??= {})[speaker] = b;
    }
  writeFileSync(MANIFEST, JSON.stringify({ version: 1, labels, clips, bleep }) + '\n');
  return n;
}

function orphans(items) {
  const used = new Set(items.map(fileOf));
  const out = [];
  const langDir = (l) => resolve(VOICE_DIR, l);
  if (!existsSync(VOICE_DIR)) return out;
  for (const l of readdirSync(VOICE_DIR).filter((d) => !d.includes('.')))
    for (const s of readdirSync(langDir(l)))
      for (const f of readdirSync(resolve(langDir(l), s))) {
        const p = resolve(langDir(l), s, f);
        if (!used.has(p.replace(/\.b\.mp3$/, '.mp3'))) out.push(p); // a bleeped copy lives as long as its clip
      }
  return out;
}

const { items, labels } = await collect();
for (const it of items) it.hash = clipHash(it.speaker, it.lang, it.text);
const missing = items.filter((it) => !existsSync(fileOf(it)));

console.log('tier | lines | missing | chars missing');
for (const t of Object.keys(TIERS)) {
  const all = items.filter((it) => it.tier === +t);
  const miss = missing.filter((it) => it.tier === +t);
  console.log(`${t} ${TIERS[t].padEnd(44)} ${String(all.length).padStart(5)} ${String(miss.length).padStart(7)} ${String(miss.reduce((s, it) => s + requestText(it).length, 0)).padStart(7)}`);
}

console.log('S6 group | lines | missing | chars missing');
for (const g of Object.keys(S6_GROUPS)) {
  const all = items.filter((it) => it.group === +g);
  const miss = missing.filter((it) => it.group === +g);
  console.log(`${g} ${S6_GROUPS[g].padEnd(48)} ${String(all.length).padStart(5)} ${String(miss.length).padStart(7)} ${String(miss.reduce((s, it) => s + requestText(it).length, 0)).padStart(7)}`);
}

if (arg('prune')) for (const f of orphans(items)) rmSync(f);
if (typeof arg('list') === 'string') {
  const list = missing.map((it) => ({ speaker: it.speaker, voice: CONFIG.speakers[it.speaker].voice, text: it.text, request: requestText(it), file: fileOf(it), hesitant: !!it.hesitant }));
  writeFileSync(arg('list'), JSON.stringify(list, null, 1));
  console.log(`listed ${list.length} missing clips, ${list.reduce((s, it) => s + it.request.length, 0)} chars`);
}
if (arg('dry') || arg('manifest')) {
  if (arg('manifest')) console.log(`manifest: ${writeManifest(items, labels)} clips`);
  process.exit(0);
}

const maxTier = +arg('tier', 5);
const onlyTier = +arg('only', 0);
const limit = +arg('limit', Infinity);
const headroom = +arg('headroom', 0.2);
const q = await quota();
let budget = q.left - Math.ceil(q.limit * headroom);
console.log(`quota: ${q.used}/${q.limit} used, budget this run ${budget} chars`);

let done = 0;
let spent = 0;
const s6 = arg('s6') || arg('group');
const only = arg('group') ? +arg('group') : 0;
const queue = s6
  ? missing.filter((it) => (only ? it.group === only : it.group)).sort((a, b) => a.group - b.group || a.sub - b.sub)
  : missing.filter((it) => (onlyTier ? it.tier === onlyTier : it.tier <= maxTier));
for (const it of queue) {
  if (done >= limit) break;
  const cost = requestText(it).length;
  if (cost > budget) {
    console.log('budget reached, stopping');
    break;
  }
  try {
    const buf = await tts(it);
    mkdirSync(resolve(VOICE_DIR, it.lang, it.speaker), { recursive: true });
    writeFileSync(fileOf(it), buf);
  } catch (e) {
    console.error(`failed [${it.speaker}] ${it.text}: ${e.message}`);
    if (/quota|401|402/.test(e.message)) break;
    continue;
  }
  budget -= cost;
  spent += cost;
  done++;
  if (done % 25 === 0) {
    writeManifest(items, labels);
    console.log(`${done} clips, ${spent} chars`);
  }
}
console.log(`generated ${done} clips, ${spent} chars; manifest: ${writeManifest(items, labels)} clips`);
const after = await quota();
console.log(`quota now: ${after.used}/${after.limit} (${after.left} left)`);
