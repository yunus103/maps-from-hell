// Shared helpers for the ElevenLabs audio tools. Run the tools with `node --env-file=.env tools/audio/<tool>.mjs`.
import { execFileSync } from 'node:child_process';
import { readFileSync } from 'node:fs';
import { dirname, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';

export const ROOT = resolve(dirname(fileURLToPath(import.meta.url)), '../..');
export const PUBLIC_AUDIO = resolve(ROOT, 'public/audio');
export const FFMPEG = process.env.FFMPEG ?? 'C:/ffmpeg/bin/ffmpeg.exe';
export const FFPROBE = process.env.FFPROBE ?? 'C:/ffmpeg/bin/ffprobe.exe';
export const CONFIG = JSON.parse(readFileSync(resolve(ROOT, 'tools/audio/voices.json'), 'utf8'));

// Must stay identical to clipHash() in src/game/voice.ts: the runtime finds a clip by hashing what it is about to say.
export function clipHash(speaker, lang, text) {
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

// Same as fill() in voice.ts without params: lines with {params} are not pre-generated.
export const spoken = (text) => text.replaceAll('*', '').replace(/(?<!\.)\.\.(?!\.)/g, '.');

export function apiKey() {
  const k = process.env.ELEVENLABS_API_KEY;
  if (!k) throw new Error('ELEVENLABS_API_KEY missing: run with node --env-file=.env');
  return k;
}

export async function api(path, init = {}) {
  const r = await fetch(`https://api.elevenlabs.io${path}`, {
    ...init,
    headers: { 'xi-api-key': apiKey(), 'content-type': 'application/json', ...(init.headers ?? {}) },
  });
  if (!r.ok) throw new Error(`${path} -> ${r.status} ${(await r.text()).slice(0, 400)}`);
  return r;
}

export async function quota() {
  const s = await (await api('/v1/user/subscription')).json();
  return { used: s.character_count, limit: s.character_limit, left: s.character_limit - s.character_count };
}

export function duration(file) {
  const out = execFileSync(FFPROBE, ['-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', file]);
  return Math.round(parseFloat(String(out)) * 100) / 100;
}

export const arg = (name, def) => {
  const i = process.argv.indexOf(`--${name}`);
  if (i < 0) return def;
  const v = process.argv[i + 1];
  return v === undefined || v.startsWith('--') ? true : v;
};
