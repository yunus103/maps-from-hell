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
  6: 'pedestrian barks (npcLines.ts; not in the default --tier 5 run)',
  7: 'traffic driver shouts (npcLines.ts DRIVER; --only 7)',
};

// S6 mission voice batch, generated in this order with `gen-voice.mjs --s6` (or one group with --group N).
export const S6_GROUPS = {
  1: 'S6 door lines + twist customer lines + kapıcı/komşu',
  2: 'S6 regulars (Nermin, Rıza, Sinan visits)',
  3: 'S6 YOLDAŞ re_* lines',
  4: 'S6 special cutscene beats',
  5: 'S6 vehicle-job phone/door lines',
  6: 'S6 street / landmark moments, FTUE + first-day scenes',
};
const S6_YOLDAS = ['re_kapici', 're_ekmek', 're_sepet', 're_korna', 're_neighbour', 're_regular', 're_special'];

const LANG = 'tr';
const LIT = String.raw`('(?:[^'\\\n]|\\.)*'|"(?:[^"\\\n]|\\.)*")`;
const unquote = (lit) => lit.slice(1, -1).replace(/\\(.)/g, '$1');

// Turkish strings of a `NAME = { ... }` / `NAME = [ ... ]` block: `tr: '…'` values and t('en', 'tr') second arguments.
function blockCode(src, name) {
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
  return src.slice(start, i + 1);
}
const block = (src, name) => trStrings(blockCode(src, name));

// S6 story lines read from stories.ts: regular visit lines (speaker of the regular) and special cutscene beats.
function storyLines() {
  const src = source('missions/stories.ts');
  const out = [];
  const reg = src.indexOf('const REGULARS');
  const spec = src.indexOf('// ---------- Specials');
  const regBlock = src.slice(reg, spec);
  const starts = [...regBlock.matchAll(/\bid: '\w+', (?:slot|anchor): '\w+'[^\n]*?speaker: '(\w+)'/g)];
  const beats = (code, group) => {
    for (const m of code.matchAll(new RegExp(String.raw`\bbeat\(\s*'(\w+)',\s*\w+,\s*l\(\s*${LIT}`, 'g'))) out.push({ group, speaker: m[1], text: unquote(m[2]) });
  };
  starts.forEach((m, i) => {
    const part = regBlock.slice(m.index, starts[i + 1]?.index ?? regBlock.length);
    for (const l of part.matchAll(new RegExp(String.raw`\bline:\s*l\(\s*${LIT}`, 'g'))) out.push({ group: 2, speaker: m[1], text: unquote(l[1]) });
    beats(part, 2); // the visit's later beats (other cast, YOLDAŞ)
  });
  beats(src.slice(spec, src.indexOf('const SPECIAL_ORDER')), 4);
  beats(source('missions/moments.ts'), 6);
  return out;
}

// S6 vehicle-job phone/door lines from vehicleJobs.ts (JOBS is not exported). Riders speak in their own voice,
// other customers are unknown until the board is built, so both customer voices. sub: sedan jobs, moto jobs, the rest.
function jobLines() {
  const src = source('missions/vehicleJobs.ts');
  const jobs = [...src.matchAll(/\{\s*id: '(\w+)', name: t\([^)]*\), vehicles: \[([^\]]*)\]/g)].map((m) => ({ at: m.index, veh: m[2] }));
  const subOf = (at) => {
    const v = [...jobs].reverse().find((j) => j.at <= at)?.veh ?? '';
    return v.includes('sedan') ? 0 : v.includes('moto') ? 1 : 2;
  };
  const out = [];
  const push = (at, speaker, text) => out.push({ group: 5, sub: subOf(at), speaker, text: unquote(text) });
  const T = String.raw`t\(\s*${LIT}\s*,\s*${LIT}\s*\)`;
  for (const m of src.matchAll(new RegExp(String.raw`ride\(\s*'[^']+',\s*'(\w+)',\s*${LIT},\s*${LIT},\s*${T},\s*${T}\s*\)`, 'g'))) {
    push(m.index, m[1], m[5]);
    push(m.index, m[1], m[7]);
  }
  for (const m of src.matchAll(new RegExp(String.raw`\b(?:phone|door):\s*${T}`, 'g'))) {
    push(m.index, 'customer_f', m[2]);
    push(m.index, 'customer_m', m[2]);
  }
  return out;
}

function trStrings(code) {
  const out = [];
  for (const m of code.matchAll(new RegExp(String.raw`\btr:\s*${LIT}`, 'g'))) out.push(unquote(m[1]));
  for (const m of code.matchAll(new RegExp(String.raw`\bt\(\s*${LIT}\s*,\s*${LIT}\s*\)`, 'g'))) out.push(unquote(m[2]));
  return out;
}

const source = (f) => readFileSync(resolve(ROOT, 'src/game', f), 'utf8');

function yoldasTier(id) {
  if (/^(dir|then|hes|sug|rude|rhyme|ftue|shift|mrg)_/.test(id)) return 1;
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
  const voiceless = []; // speakers without a voice in voices.json yet: their lines can be listed, not generated
  const labels = {}; // subtitle label (en) -> speaker key, for the runtime
  const add = (tier, speaker, text, extra = {}) => {
    if (text.includes('{')) return; // params are filled at runtime: TTS fallback
    const s = spoken(text).trim();
    if (!/\p{L}/u.test(s)) return; // "…" alone
    (CONFIG.speakers[speaker] ? items : voiceless).push({ tier, speaker, lang: LANG, text: s, ...extra });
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
        // Persona b only ever says the first take of the plain directions (voice.ts).
        for (const v of speaker === 'yoldas_b' && id.startsWith('dir_') ? [line.text] : [line.text, ...(line.variants ?? [])])
          for (const text of expand(id, v[LANG], domains)) add(yoldasTier(id), speaker, text, { mood: line.mood, id, hesitant: id.startsWith('hes_'), ...(S6_YOLDAS.includes(id) ? { group: 3, sub: 0 } : {}) });
    }

    const { PASSENGERS } = await server.ssrLoadModule('/src/game/passengers.ts');
    for (const [id, def] of Object.entries(PASSENGERS)) {
      labels[def.speaker.label.en] = id;
      for (const list of Object.values(def.lines)) for (const l of list) add(3, id, l[def.speaker.lang ?? LANG], { lang: def.speaker.lang ?? LANG }); // Steve speaks English in both languages
    }

    // Twist greetings: sarma is Teyze's, phone_dead any other passenger's (shift.ts orderTwist).
    const greet = block(source('passengers.ts'), 'TWIST_GREET');
    for (const [id, def] of Object.entries(PASSENGERS)) {
      if (def.speaker.lang !== 'en') add(3, id, id === 'teyze' ? greet[0] : greet[1]);
      else add(3, id, unquote(source('passengers.ts').match(new RegExp(String.raw`phone_dead: t\(${LIT}`))[1]), { lang: 'en' });
    }

    const cust = await server.ssrLoadModule('/src/game/customers.ts');
    for (const n of cust.CUSTOMER_NAMES) labels[n.en] = customerSpeaker(n.en);
    const custTexts = [
      ...cust.PHONE_LINES.map((l) => l[LANG]),
      ...Object.values(cust.PHONE_ITEM_LINES).map((l) => l[LANG]),
    ];
    // A phone call comes before the door opens, so its customer is unknown: both voices.
    for (const sp of ['customer_f', 'customer_m']) for (const t of custTexts) add(4, sp, t);

    // S6 group 1: door lines (each only in its tagged voice) and the twist lines.
    for (const [id, tag] of Object.entries({ shout_f: 'customer_f', shout_m: 'customer_m', kapiciDoor: 'customer_m', neighbourDoor: 'customer_f' }))
      for (const l of cust.TWIST_LINES[id]) add(4, tag, l[LANG], { group: 1, sub: 0 });
    for (const [id, list] of Object.entries(cust.TWIST_LINES)) {
      if (/^(shout_|kapiciDoor|neighbourDoor)/.test(id)) continue;
      for (const sp of ['customer_f', 'customer_m']) for (const l of list) add(4, sp, l[LANG], { group: 1, sub: id === 'sepetDoor' ? 0 : 1 });
    }
    for (const l of Object.values(cust.CUSTOMER_LINES).flat()) add(4, l.voice, l[LANG], { group: 1, sub: 2 });
    // {n} = pieces left: every number that arrives in that state (loads.ts).
    const { arrival, newLoad } = await server.ssrLoadModule('/src/game/loads.ts');
    for (const [key, byState] of Object.entries(cust.ITEM_LINES)) for (const [state, list] of Object.entries(byState)) for (const l of list) {
      if (!l[LANG].includes('{n}')) add(4, l.voice, l[LANG], { group: 1, sub: 2 });
      else for (let load = newLoad({ package: 'fragile', soul: key }, 1); load.left > 0; load.left--) if (arrival(load) === state) add(4, l.voice, l[LANG].replace('{n}', load.left), { group: 1, sub: 2 });
    }
    for (const l of Object.values(cust.CAKE_LINES).flat(2)) add(4, l.voice, l[LANG], { group: 1, sub: 2 });
    const { PARROT_LINES, TV_LINES } = await server.ssrLoadModule('/src/game/loadLines.ts');
    for (const [speaker, list] of [['parrot', Object.values(PARROT_LINES).flatMap((s) => Object.values(s))], ['spiker', Object.values(TV_LINES).flat()]]) {
      for (const l of list) add(4, speaker, l[LANG]);
    }

    // The cutscenes of the car from the scrapyard.
    const { SCENE_LINES, PAINT_SETTLED } = await server.ssrLoadModule('/src/ui/buildSceneLines.ts');
    for (const l of [...Object.values(SCENE_LINES).flat(), PAINT_SETTLED]) add(5, l.who, l.text[LANG], { mood: l.mood });

    // Pedestrian barks: every archetype in its own voice; gather/argue lines exist once per voice.
    const { ARCHETYPES } = await server.ssrLoadModule('/src/world/pedCast.ts');
    const npc = await server.ssrLoadModule('/src/game/npcLines.ts');
    for (const arch of ARCHETYPES)
      for (const topic of ['hit', 'near', 'horn', 'pass', 'stopTraffic', 'gather', 'argue'])
        for (const l of npc.npcLines(arch, topic)) add(6, npc.NPC_SPEAKER[arch], l[LANG]);
    // Traffic drivers: every line in each driver voice (the car decides who is behind the wheel).
    for (const topic of ['hit', 'near'])
      for (const l of npc.driverLines(topic)) for (const sp of npc.DRIVER_VOICES) add(7, sp, l[LANG]);
    for (const l of npc.driverShortLines()) for (const sp of npc.DRIVER_VOICES) add(7, sp, l[LANG]);
    for (const l of npc.kadinLines()) add(7, npc.KADIN_SPEAKER, l[LANG]);
    // Tier 5: outside the packs, so the intro's clips are fetched only when it plays.
    const { INTRO } = await server.ssrLoadModule('/src/game/intro/script.ts');
    for (const b of INTRO) add(5, 'yoldas', b.line[LANG], { mood: b.mood });

    const { REMATCH_LINES } = await server.ssrLoadModule('/src/game/rematchLines.ts');
    for (const c of Object.values(REMATCH_LINES)) for (const l of c.lines) add(5, 'yoldas', l.text[LANG], { mood: c.mood });

    const { ENCOUNTER_LINES, DARE_LINES } = await server.ssrLoadModule('/src/game/encounterLines.ts');
    for (const beat of [...Object.values(ENCOUNTER_LINES).flat(2), ...Object.values(DARE_LINES).flatMap((d) => Object.values(d).flat())]) {
      for (const speaker of beat.who === 'customer' ? ['customer_f', 'customer_m'] : [beat.who]) add(5, speaker, beat.text[LANG], { ...(beat.mood ? { mood: beat.mood } : {}), ...(speaker === 'tourist' ? { lang: 'en' } : {}) });
    }

    const { WEEKDAYS, SPECIAL_WEEKS } = await server.ssrLoadModule('/src/game/dailyProgramme.ts');
    for (const day of [...WEEKDAYS, ...SPECIAL_WEEKS.flatMap((w) => Object.values(w.days))])
      for (const l of day.says) add(5, 'yoldas', l.text[LANG], { mood: l.mood });
  } finally {
    await server.close();
  }

  for (const it of [...storyLines(), ...jobLines()]) add(4, it.speaker, it.text, { group: it.group, sub: it.sub ?? 0 });

  for (const t of [
    ...trStrings(source('drift.ts')),
    ...block(source('packageFx.ts'), 'YOLDAS_FRAGILE'),
    ...block(source('packageFx.ts'), 'YOLDAS_DRIFT'),
    ...block(source('packageFx.ts'), 'YOLDAS_HEAVY'),
    ...block(source('passengers.ts'), 'RETORTS'),
    ...block(source('passengers.ts'), 'SULKS'),
    ...block(source('passengers.ts'), 'WHISPER_SLEEPS'),
    ...block(source('passengers.ts'), 'WHISPER_WOKE'),
    ...block(source('shift.ts'), 'CONTINUE_LINE'),
    ...block(source('shift.ts'), 'PED_LINES'),
    ...block(source('mechanic.ts'), 'HINT_LINE'),
  ]) add(5, 'yoldas', t);
  for (const t of block(source('planChange.ts'), 'PLAN_CHANGED')) add(5, 'yoldas', t, { mood: 'sarcastic' });
  for (const m of source('missions/bigJobs.ts').matchAll(new RegExp(String.raw`\byoldas: l\(${LIT}`, 'g'))) add(5, 'yoldas', unquote(m[1]));
  for (const m of source('missions/finale.ts').matchAll(new RegExp(String.raw`\bsays\('(\w+)', ${LIT}`, 'g'))) add(5, 'yoldas', unquote(m[2]), { mood: m[1] });
  for (const t of block(source('mechanic.ts'), 'LINES')) add(5, 'mechanic', t);
  // Kerem's online meeting: the boss on the phone, and his answers.
  for (const t of block(source('passengers.ts'), 'MEETING_BOSS')) add(4, 'customer_m', t);
  for (const t of block(source('passengers.ts'), 'MEETING_KEREM')) add(3, 'plaza', t);

  if (voiceless.length) console.warn(`no voice in voices.json yet: ${[...new Set(voiceless.map((it) => it.speaker))].join(', ')} (${voiceless.length} lines left out)`);

  // Dedupe by speaker + text, keeping the most urgent tier.
  const seen = new Map();
  for (const it of items.sort((a, b) => a.tier - b.tier)) {
    const k = `${it.speaker}|${it.text}`;
    const prev = seen.get(k);
    if (!prev) seen.set(k, it);
    else if (it.group && (!prev.group || it.group < prev.group)) [prev.group, prev.sub] = [it.group, it.sub];
  }
  return { items: [...seen.values()], labels, voiceless };
}
