// Generates music (ElevenLabs Music) and sound effects (ElevenLabs SFX) that are missing from public/audio,
// then compresses them with ffmpeg. Existing files are skipped; delete one to regenerate it.
//
//   node --env-file=.env tools/audio/gen-fx.mjs --sfx | --music | --ambience [--only name] [--dry]
import { existsSync, mkdirSync, statSync, unlinkSync, writeFileSync } from 'node:fs';
import { execFileSync, spawnSync } from 'node:child_process';
import { tmpdir } from 'node:os';
import { resolve } from 'node:path';
import { FFMPEG, PUBLIC_AUDIO, api, arg, duration, quota } from './lib.mjs';

const NO_VOX = 'instrumental, no vocals, no singing, no choir';

// loop: crossfade the tail into the head so the file loops without a seam.
export const MUSIC = [
  { name: 'sting_update', ms: 5000, prompt: `Short glitchy corporate software-update jingle: bright synth marimba arpeggio, a cheerful "installing" ascending chime, then a tiny digital stutter and a hopeful resolve. Upbeat tech startup branding. ${NO_VOX}.` },
  { name: 'jingle_payout', ms: 4000, prompt: `Very short happy payout jingle: cash-register sparkle, bouncy darbuka hit, quick bright bağlama and brass riff ending on a triumphant chord. Turkish pop flavour. ${NO_VOX}.` },
  { name: 'sting_shift_end', ms: 7000, prompt: `Short end-of-shift sting: tired but warm Turkish arabesque string swell with a darbuka roll, ending on a sustained minor-to-major chord, a bit melodramatic and funny. ${NO_VOX}.` },
  { name: 'title', ms: 60000, loop: true, prompt: `Title theme for a comedic driving game set in Istanbul: driving 1970s Anatolian funk-rock groove, electric bağlama riff, wah guitar, fat bass line, punchy drums with darbuka, retro organ stabs, cheeky and confident, 112 BPM, steady loopable groove with no intro or ending. ${NO_VOX}.` },
  { name: 'radio_anatolian', ms: 75000, loop: true, prompt: `Car radio track: psychedelic Anatolian rock jam, fuzzy electric bağlama lead, groovy bass, tight drums with tambourine, warm vintage tape sound, 120 BPM, steady loopable groove with no intro or ending. ${NO_VOX}.` },
  { name: 'radio_arabesk', ms: 75000, loop: true, prompt: `Car radio track: light Turkish arabesque pop instrumental, lush string section, kanun and oud melody, darbuka and soft electronic beat, bittersweet and slightly over-dramatic, 95 BPM, steady loopable groove with no intro or ending. ${NO_VOX}.` },
  { name: 'radio_lofi', ms: 75000, loop: true, prompt: `Car radio track: mellow lo-fi hip hop beat with a Turkish twist, dusty drums, vinyl crackle, warm Rhodes chords, a sampled-sounding oud and ney melody, late night city drive, 82 BPM, steady loopable groove with no intro or ending. ${NO_VOX}.` },
  // Dec 17 radio expansion (generated via the ElevenLabs MCP at the launch discount; raw files dropped into the cache dir).
  { name: 'radio_baglama_fuzz', ms: 80000, loop: true, prompt: `Car radio track: 1970s Anatolian psychedelic rock, heavy fuzz electric bağlama lead riff, swirling Hammond organ, driving bass line, loose groovy drums with tambourine, warm vintage tape saturation, 126 BPM, confident and cheeky, steady loopable groove with no intro or ending. ${NO_VOX}.` },
  { name: 'radio_kornaya_bas', ms: 80000, loop: true, prompt: `Car radio track: fast Turkish roman havası / çiftetelli funk, wailing G-clarinet lead, tight darbuka and def rhythm in 9/8 feel, fat funky bass guitar, kanun flourishes, wedding-party energy, 130 BPM, steady loopable groove with no intro or ending. ${NO_VOX}.` },
  { name: 'radio_yagmurlu_kopru', ms: 80000, loop: true, prompt: `Car radio track: melodramatic Turkish arabesque instrumental, sweeping string orchestra, electric bağlama melody, crying violin solo, darbuka and soft drum machine, rainy night on a bridge, bittersweet and over-the-top, 90 BPM, steady loopable groove with no intro or ending. ${NO_VOX}.` },
  { name: 'radio_fantezi_gece', ms: 80000, loop: true, prompt: `Car radio track: 1980s Turkish fantezi pop instrumental, lush synth strings, bouncy darbuka, kanun runs, slap bass, cheesy keyboard lead, nightclub glamour with a wink, 100 BPM, steady loopable groove with no intro or ending. ${NO_VOX}.` },
  { name: 'radio_gece_vardiyasi', ms: 80000, loop: true, prompt: `Car radio track: mellow lo-fi hip hop for a late night shift, dusty boom-bap drums, warm Rhodes chords, breathy ney flute melody, soft rain and vinyl crackle, calm city lights, 78 BPM, steady loopable groove with no intro or ending. ${NO_VOX}.` },
  { name: 'radio_cay_molasi', ms: 80000, loop: true, prompt: `Car radio track: jazzy lo-fi tea-break groove, plucked kanun melody, upright double bass, brushed drums, muted trumpet accents, a faint tea glass clink texture, cozy afternoon, 85 BPM, steady loopable groove with no intro or ending. ${NO_VOX}.` },
  { name: 'radio_kirmizi_isik', ms: 80000, loop: true, prompt: `Car radio track: 1980s Turkish disco, four-on-the-floor kick, slap bass, synth brass stabs, funky rhythm guitar, catchy electric saz hook, glittery and cheeky, 118 BPM, steady loopable groove with no intro or ending. ${NO_VOX}.` },
  { name: 'radio_sag_serit', ms: 80000, loop: true, prompt: `Car radio track: night-drive synthwave with Turkish flavour, pulsing analog bass arpeggio, gated reverb drums layered with darbuka, shimmering pads, oud-like synth lead, neon highway, 110 BPM, steady loopable groove with no intro or ending. ${NO_VOX}.` },
  { name: 'radio_son_teslimat', ms: 80000, loop: true, prompt: `Car radio track: frantic Turkish surf rock chase, twangy tremolo-picked electric guitar, cümbüş riffs, galloping drums, walking bass, spy-movie tension with comedic swagger, 140 BPM, steady loopable groove with no intro or ending. ${NO_VOX}.` },
];

export const SFX = [
  { name: 'crunch_light', s: 1, prompt: 'Light car fender bender: short plastic bumper crunch and thud, close mic' },
  { name: 'crunch_heavy', s: 1.5, prompt: 'Heavy car crash impact: loud metal crunch, bending sheet metal, short debris rattle' },
  { name: 'glass_break', s: 1.5, prompt: 'Car window glass shattering, sharp break and tinkling shards falling' },
  { name: 'cake_splat', s: 1, prompt: 'Cream cake splatting inside a cardboard box, wet squishy splat, cartoonish' },
  { name: 'horn_tr', s: 1.2, prompt: 'Two short impatient honks of a small old European city car horn, Istanbul traffic' },
  { name: 'tea_clink', s: 0.8, prompt: 'Thin tulip-shaped Turkish tea glass clinking on its glass saucer with a small spoon' },
  { name: 'coin', s: 1, prompt: 'Coins dropping on a counter with a bright cash register cha-ching, game reward' },
  { name: 'stamp', s: 0.6, prompt: 'Rubber stamp slammed on paper on a wooden desk, single firm thump' },
  { name: 'whoosh', s: 0.8, prompt: 'Fast car passing very close, short air whoosh, near miss' },
  { name: 'screech_loop', s: 3, loop: true, prompt: 'Continuous car tire screech while drifting on asphalt, steady sustained squeal' },
  { name: 'pigeons_flutter', s: 1.5, prompt: 'Flock of pigeons suddenly taking off, wings flapping, a few startled coos' },
];

// City ambience (src/game/ambience.ts). Generated through the ElevenLabs MCP (launch discount) and dropped into the raw
// cache; `tts` entries are vendor calls in the NPC voices of voices.json (eleven_v4) and must come from there.
// af: an extra ffmpeg filter before the peak normalise (the hurdacı's megaphone).
const MEGAPHONE = 'highpass=f=550,lowpass=f=3200,volume=10dB,alimiter=limit=0.6,aecho=0.6:0.4:60:0.25';
export const AMBIENCE = [
  { name: 'amb_shore', s: 30, loop: true, prompt: 'Calm sea waves lapping against a stone quay, gentle water slaps on the sea wall, a distant small boat motor chugging, light sea breeze, seagulls far away, continuous harbour ambience, no music' },
  { name: 'amb_street', s: 30, loop: true, prompt: 'Busy city street ambience heard from the sidewalk: distant traffic hum, occasional far car horns, scooters passing in the distance, indistinct pedestrian murmur, continuous, no music, no close voices' },
  { name: 'amb_market', s: 30, loop: true, prompt: 'Crowded open-air street market ambience: lively indistinct crowd chatter, vendors calling out far away, tea glasses clinking on saucers, a metal shop shutter rolling, footsteps on stone, continuous, no music' },
  { name: 'amb_quiet', s: 30, loop: true, prompt: 'Quiet residential back street in an old hillside neighbourhood: sparrows chirping, children playing far away, a window being shut, a scooter far off, calm daytime, continuous, no music' },
  { name: 'amb_industry', s: 30, loop: true, prompt: 'Small car repair workshop district ambience: distant metal hammering, an angle grinder in a garage, an air compressor running, an engine revving in a repair shop, impact wrench bursts, continuous, no music' },
  { name: 'amb_pier', s: 30, loop: true, prompt: 'Busy ferry pier ambience: a big passenger ferry diesel engine idling, mooring ropes creaking, water sloshing against the hull, commuters murmuring and walking on wooden boards, seagulls, continuous, no music' },
  { name: 'amb_bridge', s: 30, loop: true, prompt: 'On a busy city bridge over the sea: steady traffic rumbling over the bridge deck, gusty sea wind, water lapping below, fishing reels clicking nearby, seagulls crying, continuous, no music' },
  { name: 'amb_galata', s: 30, loop: true, prompt: 'Narrow steep cobblestone street in a historic tourist quarter: busy crowd murmuring in many languages, footsteps on cobblestones, cafe cups and plates, a distant acoustic street guitarist, continuous ambience' },
  { name: 'gull_1', s: 3, prompt: 'A single seagull calling loudly overhead, three sharp cries, outdoors by the sea' },
  { name: 'gull_2', s: 4, prompt: 'Two seagulls squabbling with laughing long calls, flying past, outdoors harbour' },
  { name: 'ferry_horn', s: 6, prompt: 'A deep long passenger ferry horn blast across the water, heard from the shore at a distance, echoing over the sea' },
  { name: 'bus_brake', s: 3, prompt: 'A city bus pulling up: air brakes hissing loudly, then the pneumatic door opening' },
  { name: 'dog_bark', s: 3, prompt: 'A street dog barking four times down an alley, a bit distant, outdoors' },
  { name: 'reel_cast', s: 4, prompt: 'Fisherman casting a fishing rod from a bridge: whoosh of the rod, the reel spinning fast, a small splash of the sinker in the sea below' },
  { name: 'call_simit_1', tts: 'customer_m', prompt: '[shouting] Simiiit! Taze simit, sıcak sıcak!' },
  { name: 'call_simit_2', tts: 'mechanic', prompt: '[shouting] Simitçiii! Gevrek var gevrek!' },
  { name: 'call_hurda_1', tts: 'mechanic', af: MEGAPHONE, prompt: '[shouting, drawn out] Hurdacııı! Eski buzdolabı, çamaşır makinesi, hurdalar alıyoruuum!' },
  { name: 'call_hurda_2', tts: 'abi', af: MEGAPHONE, prompt: '[shouting, drawn out] Eskiciii! Bozuk ne varsa alırıııım!' },
  { name: 'call_balik', tts: 'oltaci', prompt: '[shouting] Taze balık! Hamsi var, istavrit var, canlı canlı!' },
  { name: 'call_cay', tts: 'abi', prompt: '[calling out loudly] Çaaay! Taze çay, kim istedi?' },
  { name: 'call_midye', tts: 'student', prompt: '[calling out loudly] Midye var midye! Limonlu midye!' },
];

function loopify(src, dst, fadeS) {
  const L = duration(src);
  const F = fadeS;
  const f = [
    `[0]atrim=0:${F},asetpts=PTS-STARTPTS,afade=t=in:d=${F}[a]`,
    `[0]atrim=${L - F}:${L},asetpts=PTS-STARTPTS,afade=t=out:d=${F}[b]`,
    `[a][b]amix=inputs=2:normalize=0[x]`,
    `[0]atrim=${F}:${L - F},asetpts=PTS-STARTPTS[m]`,
    `[x][m]concat=n=2:v=0:a=1[o]`,
  ].join(';');
  execFileSync(FFMPEG, ['-y', '-v', 'error', '-i', src, '-filter_complex', f, '-map', '[o]', '-ar', '44100', '-b:a', '112k', dst]);
}

// Peak level in dB (ffmpeg volumedetect).
function peak(file) {
  const r = spawnSync(FFMPEG, ['-hide_banner', '-i', file, '-af', 'volumedetect', '-f', 'null', '-'], { encoding: 'utf8' });
  return parseFloat(/max_volume: (-?[\d.]+) dB/.exec(r.stderr)[1]);
}

// SFX come back at very different levels: normalise every peak to -1 dB.
function encode(src, dst, { mono = false, kbps = 112, normalize = false, af = '' } = {}) {
  if (af) {
    const wav = `${dst}.tmp.wav`;
    execFileSync(FFMPEG, ['-y', '-v', 'error', '-i', src, '-af', af, wav]);
    encode(wav, dst, { mono, kbps, normalize });
    unlinkSync(wav);
    return;
  }
  const args = ['-y', '-v', 'error', '-i', src];
  if (normalize) args.push('-af', `volume=${(-1 - peak(src)).toFixed(1)}dB`);
  if (mono) args.push('-ac', '1');
  args.push('-ar', '44100', '-b:a', `${kbps}k`, dst);
  execFileSync(FFMPEG, args);
}

const kind = arg('music') ? 'music' : arg('sfx') ? 'sfx' : arg('ambience') ? 'ambience' : null;
if (!kind) throw new Error('pass --music, --sfx or --ambience');
const only = arg('only');
const list = (kind === 'music' ? MUSIC : kind === 'sfx' ? SFX : AMBIENCE).filter((x) => !only || x.name === only);
const dir = resolve(PUBLIC_AUDIO, kind);
const tmp = resolve(tmpdir(), 'maps-from-hell-audio-raw', kind); // raw API output: re-encoding never pays twice
mkdirSync(tmp, { recursive: true });
mkdirSync(dir, { recursive: true });

// Quota is informational; raw files dropped in by hand (MCP generations) process offline.
const safeQuota = () => quota().catch(() => 'n/a');
console.log('quota before', await safeQuota());
for (const x of list) {
  const out = resolve(dir, `${x.name}.mp3`);
  if (existsSync(out)) continue;
  if (arg('dry')) {
    console.log('missing', x.name);
    continue;
  }
  const raw = resolve(tmp, `${x.name}.mp3`);
  if (!existsSync(raw) && x.tts) throw new Error(`${x.name}: vendor calls come from the MCP (voice ${x.tts}); drop the raw file in ${tmp}`);
  if (!existsSync(raw)) {
    const r =
      kind === 'music'
        ? await api('/v1/music?output_format=mp3_44100_128', {
            method: 'POST',
            body: JSON.stringify({ prompt: x.prompt, music_length_ms: x.ms, model_id: 'music_v2_5', force_instrumental: true }),
          })
        : await api('/v1/sound-generation?output_format=mp3_44100_128', {
            method: 'POST',
            body: JSON.stringify({ text: x.prompt, model_id: 'eleven_text_to_sound_v3', duration_seconds: x.s, prompt_influence: 0.5, loop: !!x.loop }),
          });
    writeFileSync(raw, Buffer.from(await r.arrayBuffer()));
  }
  if (kind === 'music' && x.loop) loopify(raw, out, 2);
  else if (kind === 'music') encode(raw, out, { kbps: 112 });
  else encode(raw, out, { mono: true, kbps: 64, normalize: true, af: x.af });
  console.log(`${x.name}: ${duration(out)} s, ${Math.round(statSync(out).size / 1024)} KB`);
  console.log('  quota', await safeQuota());
}
