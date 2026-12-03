// Collects every pre-generatable Turkish spoken line with its speaker and priority tier.
// Game modules are loaded through Vite's SSR loader (as tools/runSim.mjs does); a few unexported
// line tables are read from source with a small literal scanner.
import { readFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { createServer } from 'vite';
import { CONFIG, ROOT, spoken } from './lib.mjs';

export const TIERS = {
  1: 'YOLDAŞ directions, tells, FTUE, shift',
  2: 'YOLDAŞ reactions',
  3: 'passengers',
  4: 'customers',
  5: 'rest (updates, ads, misc YOLDAŞ, mechanic)',
};

const LANG = 'tr';
const LIT = String.raw`('(?:[^'\\\n]|\\.)*'|"(?:[^"\\\n]|\\.)*")`;
const unquote = (lit) => lit.slice(1, -1).replace(/\\(.)/g, '$1');

// Turkish strings of a `NAME = { ... }` / `NAME = [ ... ]` block: `tr: '…'` values and t('en', 'tr') second arguments.
function block(src, name) {
  const at = src.search(new RegExp(String.raw`\b${name}\b[^=\n]*=\s*[\[{]`));
  if (at < 0) throw new Error(`block ${name} not found`);
  const start = src.indexOf('=', at) + 1;
  let depth = 0;
  let i = start;
  for (; i < src.length; i++) {
    const c = src[i];
    if (c === "'" || c === '"' || c === '`') {
      for (i++; i < src.length && src[i] !== c; i++) if (src[i] === '\\') i++;
    } else if (c === '{' || c === '[') depth++;
    else if ((c === '}' || c === ']') && --depth === 0) break;
  }
  return trStrings(src.slice(start, i + 1));
}

function trStrings(code) {
  const out = [];
  for (const m of code.matchAll(new RegExp(String.raw`\btr:\s*${LIT}`, 'g'))) out.push(unquote(m[1]));
  for (const m of code.matchAll(new RegExp(String.raw`\bt\(\s*${LIT}\s*,\s*${LIT}\s*\)`, 'g'))) out.push(unquote(m[2]));
  return out;
}

const source = (f) => readFileSync(resolve(ROOT, 'src/game', f), 'utf8');

function yoldasTier(id) {
  if (/^(dir|hes|sug|rude|rhyme|ftue|shift|mrg)_/.test(id)) return 1;
  if (/^re_/.test(id)) return 2;
  return 5;
}

// Finite values a line's {param} takes at runtime, matching how the call sites format them (read-only mirror):
// re_picked_up gets the dropoff name without a trailing "." (shift.ts), ad_sponsor a shop name (navigator.ts),
// re_crash_count the counts in COUNT_AT (lines.ts), pre_* the PRECISE_DIST distances and conf_* the CONF_PERCENT
// values (navigator.ts only says numbers from those lists).
function paramDomains(places, lines) {
  const nonMech = places.filter((p) => p.kind !== 'mechanic');
  const count = /COUNT_AT\s*=\s*\[([^\]]*)\]/.exec(source('lines.ts'));
  return {
    re_picked_up: { name: nonMech.map((p) => p.name[LANG].replace(/\.$/, '')) },
    ad_sponsor: { name: places.filter((p) => p.kind === 'shop').map((p) => p.name[LANG]) },
    re_crash_count: { n: count ? count[1].split(',').map((x) => x.trim()) : [] },
    ...Object.fromEntries(['left', 'right', 'straight'].flatMap((dir) => [
      [`pre_${dir}`, { d: lines.PRECISE_DIST.map((d) => lines.distText(d, LANG)) }],
      [`conf_${dir}`, { p: lines.CONF_PERCENT.map(String) }],
    ])),
  };
}

// Every final text of a template over its param domains; a template whose params have no domain yields nothing.
function expand(id, text, domains) {
  const keys = [...new Set([...text.matchAll(/\{(\w+)\}/g)].map((m) => m[1]))];
  let out = [text];
  for (const k of keys) {
    const values = domains[id]?.[k] ?? [];
    out = out.flatMap((t) => values.map((v) => t.replaceAll(`{${k}}`, v)));
  }
  return out;
}

export const customerSpeaker = (nameEn) =>
  CONFIG.femaleNameMarkers.some((m) => nameEn.includes(m)) ? 'customer_f' : 'customer_m';

export async function collect() {
  const server = await createServer({ server: { middlewareMode: true, hmr: false }, appType: 'custom', logLevel: 'error' });
  const items = [];
  const labels = {}; // subtitle label (en) -> speaker key, for the runtime
  const add = (tier, speaker, text, extra = {}) => {
    if (text.includes('{')) return; // params are filled at runtime: TTS fallback
    const s = spoken(text).trim();
    if (!/\p{L}/u.test(s)) return; // "…" alone
    items.push({ tier, speaker, lang: LANG, text: s, ...extra });
  };
  try {
    const lines = await server.ssrLoadModule('/src/game/lines.ts');
    const { LINES } = lines;
    const { PLACES } = await server.ssrLoadModule('/src/world/district.ts');
    const domains = paramDomains(PLACES, lines);
    for (const [id, line] of Object.entries(LINES)) {
      // Merge Update: mrg_* are said by persona b, which may also say the plain directions (SayOptions.persona).
      const speakers = id.startsWith('mrg_') || line.persona === 'b' ? ['yoldas_b'] : id.startsWith('dir_') ? ['yoldas', 'yoldas_b'] : ['yoldas'];
      for (const speaker of speakers)
        for (const v of [line.text, ...(line.variants ?? [])])
          for (const text of expand(id, v[LANG], domains)) add(yoldasTier(id), speaker, text, { mood: line.mood, id, hesitant: id.startsWith('hes_') });
    }

    const { PASSENGERS } = await server.ssrLoadModule('/src/game/passengers.ts');
    for (const [id, def] of Object.entries(PASSENGERS)) {
      labels[def.speaker.label.en] = id;
      if (def.speaker.lang === 'en') continue; // the tourist speaks English: browser TTS for now
      for (const list of Object.values(def.lines)) for (const l of list) add(3, id, l[LANG]);
    }

    // Twist greetings: sarma is Teyze's, phone_dead any other passenger's (shift.ts orderTwist).
    const greet = block(source('passengers.ts'), 'TWIST_GREET');
    for (const [id, def] of Object.entries(PASSENGERS)) {
      if (def.speaker.lang === 'en') continue;
      add(3, id, id === 'teyze' ? greet[0] : greet[1]);
    }

    const cust = await server.ssrLoadModule('/src/game/customers.ts');
    for (const n of cust.CUSTOMER_NAMES) labels[n.en] = customerSpeaker(n.en);
    const custTexts = [
      ...Object.values(cust.CUSTOMER_LINES).flat().map((l) => l[LANG]),
      ...block(source('customers.ts'), 'ITEM_LINES'),
      ...cust.PHONE_LINES.map((l) => l[LANG]),
      ...Object.values(cust.PHONE_ITEM_LINES).map((l) => l[LANG]),
      ...Object.values(cust.TWIST_LINES).flat().map((l) => l[LANG]),
    ];
    // Any customer name can say any line, so each line exists in both customer voices.
    for (const sp of ['customer_f', 'customer_m']) for (const t of custTexts) add(4, sp, t);
  } finally {
    await server.close();
  }

  for (const t of [
    ...trStrings(source('drift.ts')),
    ...block(source('packageFx.ts'), 'YOLDAS_FRAGILE'),
    ...block(source('packageFx.ts'), 'YOLDAS_DRIFT'),
    ...block(source('packageFx.ts'), 'YOLDAS_HEAVY'),
    ...block(source('passengers.ts'), 'RETORTS'),
    ...block(source('passengers.ts'), 'SULKS'),
    ...block(source('shift.ts'), 'CONTINUE_LINE'),
    ...block(source('shift.ts'), 'PED_LINE'),
    ...block(source('mechanic.ts'), 'HINT_LINE'),
  ]) add(5, 'yoldas', t);
  for (const t of block(source('mechanic.ts'), 'LINES')) add(5, 'mechanic', t);

  // Dedupe by speaker + text, keeping the most urgent tier.
  const seen = new Map();
  for (const it of items.sort((a, b) => a.tier - b.tier)) {
    const k = `${it.speaker}|${it.text}`;
    if (!seen.has(k)) seen.set(k, it);
  }
  return { items: [...seen.values()], labels };
}
