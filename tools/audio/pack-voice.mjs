// Packs a build's voice clips into a few files, so a session fetches ~3 files instead of ~900 (src/voiceClips.ts
// reads them). Runs after `vite build` (npm run build), rerunnable: clips are taken from the manifest, so clips
// generated later are packed by the next build.
//   node tools/audio/pack-voice.mjs [--out dist]
// Groups by collect()'s tiers: core = 1 (directions, tells, FTUE, shift), reactions = 2, npc = 6-7 (pedestrian barks,
// driver shouts). Every other clip stays its own file, fetched when its line is said. Of a clip with swearing the
// bleeped copy (<hash>.b) is packed, which nearly everybody hears; the uncensored one stays a file. Packed clips and clips the
// manifest no longer lists are removed from the build. If collect() fails the build keeps single files only (the
// game falls back to them), so a broken line table never breaks a deploy.
import { createHash } from 'node:crypto';
import { existsSync, mkdirSync, readdirSync, readFileSync, rmSync, writeFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { arg, clipHash, ROOT } from './lib.mjs';

const VOICE = resolve(ROOT, arg('out', 'dist'), 'audio/voice');
const GROUPS = { core: [1], reactions: [2], npc: [6, 7] };

// It deletes files: only ever a build's copy, and only once (a second run would find the packed clips gone).
if (VOICE.startsWith(resolve(ROOT, 'public'))) throw new Error('pack-voice works on a build (--out dist), never on public/');
if (existsSync(resolve(VOICE, 'packs.json'))) {
  console.log('[pack-voice] already packed');
  process.exit(0);
}

const manifest = JSON.parse(readFileSync(resolve(VOICE, 'manifest.json'), 'utf8'));
const fileOf = (key) => resolve(VOICE, `${key}.mp3`); // key: lang/speaker/hash

// Clips the manifest no longer lists are dead weight in a deploy.
const listed = (lang, speaker, name) =>
  name.endsWith('.b')
    ? !!manifest.bleep?.[lang]?.[speaker]?.includes(name.slice(0, -2))
    : manifest.clips[lang]?.[speaker]?.[name] !== undefined;
let orphans = 0;
for (const lang of Object.keys(manifest.clips)) {
  const langDir = resolve(VOICE, lang);
  if (!existsSync(langDir)) continue;
  for (const speaker of readdirSync(langDir))
    for (const f of readdirSync(resolve(langDir, speaker)))
      if (f.endsWith('.mp3') && !listed(lang, speaker, f.slice(0, -4))) {
        rmSync(resolve(langDir, speaker, f));
        orphans++;
      }
}

let items;
try {
  const { collect } = await import('./collect.mjs');
  ({ items } = await collect());
} catch (e) {
  console.warn('[pack-voice] collect() failed, clips stay single files:', e.message);
  process.exit(0);
}

const tierOf = new Map(); // key -> tier (collect() keeps the most urgent one)
for (const it of items) tierOf.set(`${it.lang}/${it.speaker}/${clipHash(it.speaker, it.lang, it.text)}`, it.tier);

const index = { packs: {} };
const packed = [];
mkdirSync(resolve(VOICE, 'packs'), { recursive: true });
for (const [name, tiers] of Object.entries(GROUPS)) {
  const parts = [];
  const clips = {};
  let offset = 0;
  for (const [lang, speakers] of Object.entries(manifest.clips))
    for (const [speaker, hashes] of Object.entries(speakers))
      for (const hash of Object.keys(hashes)) {
        const bleeped = manifest.bleep?.[lang]?.[speaker]?.includes(hash);
        const key = `${lang}/${speaker}/${hash}${bleeped ? '.b' : ''}`;
        if (!tiers.includes(tierOf.get(`${lang}/${speaker}/${hash}`)) || !existsSync(fileOf(key))) continue;
        const buf = readFileSync(fileOf(key));
        clips[key] = [offset, buf.length];
        offset += buf.length;
        parts.push(buf);
        packed.push(key);
      }
  const data = Buffer.concat(parts);
  const file = `${name}.${createHash('sha1').update(data).digest('hex').slice(0, 10)}.bin`;
  writeFileSync(resolve(VOICE, 'packs', file), data);
  index.packs[name] = { file, clips };
  console.log(`[pack-voice] ${name}: ${parts.length} clips, ${(data.length / 1048576).toFixed(1)} MB -> ${file}`);
}
writeFileSync(resolve(VOICE, 'packs.json'), JSON.stringify(index));
for (const key of packed) rmSync(fileOf(key));
console.log(`[pack-voice] removed ${packed.length} packed and ${orphans} orphan clip files from the build`);
process.exit(0); // collect()'s Vite server may keep the event loop alive
