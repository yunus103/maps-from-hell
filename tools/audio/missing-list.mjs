// Writes the spoken lines that have no clip yet, numbered and grouped by who says them, for the owner to read before
// anything is generated:   node tools/audio/missing-list.mjs voice-review/eksik-sesler.md
// The same list with the target files comes from gen-voice.mjs --dry --list file.json.
import { existsSync, writeFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { collect } from './collect.mjs';
import { CONFIG, PUBLIC_AUDIO, clipHash } from './lib.mjs';

const { items, voiceless } = await collect();
const missing = [...items, ...voiceless].filter((it) => !existsSync(resolve(PUBLIC_AUDIO, 'voice', it.lang, it.speaker, `${clipHash(it.speaker, it.lang, it.text)}.mp3`)));
// A line both customer voices say is read once.
const lines = new Map();
for (const it of missing) {
  const who = it.speaker.startsWith('customer_') ? 'customer' : it.speaker;
  const at = `${who}|${it.lang}|${it.text}`;
  if (!lines.has(at)) lines.set(at, { ...it, who, clips: new Set() });
  lines.get(at).clips.add(it.speaker);
}
const byWho = Map.groupBy([...lines.values()], (l) => l.who);
const chars = missing.reduce((n, it) => n + it.text.length, 0);
let n = 0;
const out = [`# Eksik sesler`, '', `${lines.size} cümle, ${missing.length} ses kaydı, yaklaşık ${chars} karakter.`, '',
  'Cümleyi doğrudan burada değiştir. İstemediğinin başına `SİL` yaz. Numaraları değiştirme.'];
for (const [who, list] of [...byWho].sort((a, b) => b[1].length - a[1].length)) {
  const role = CONFIG.speakers[who]?.role ?? (who === 'customer' ? 'müşteriler' : 'sesi henüz seçilmedi');
  out.push('', `## ${who} (${role}): ${list.length}`, '');
  for (const l of list) out.push(`${++n}. ${l.text}${l.id ? ` _(${l.id})_` : l.mood ? ` _(${l.mood})_` : ''}${l.clips.size > 1 ? ' _(iki ses)_' : ''}`);
}
writeFileSync(process.argv[2], out.join('\n') + '\n');
console.log(out[2]);
