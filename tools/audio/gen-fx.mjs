// Generates music (ElevenLabs Music) and sound effects (ElevenLabs SFX) that are missing from public/audio,
// then compresses them with ffmpeg. Existing files are skipped; delete one to regenerate it.
//
//   node --env-file=.env tools/audio/gen-fx.mjs --sfx | --music [--only name] [--dry]
import { existsSync, mkdirSync, statSync, writeFileSync } from 'node:fs';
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
function encode(src, dst, { mono = false, kbps = 112, normalize = false } = {}) {
  const args = ['-y', '-v', 'error', '-i', src];
  if (normalize) args.push('-af', `volume=${(-1 - peak(src)).toFixed(1)}dB`);
  if (mono) args.push('-ac', '1');
  args.push('-ar', '44100', '-b:a', `${kbps}k`, dst);
  execFileSync(FFMPEG, args);
}

const kind = arg('music') ? 'music' : arg('sfx') ? 'sfx' : null;
if (!kind) throw new Error('pass --music or --sfx');
const only = arg('only');
const list = (kind === 'music' ? MUSIC : SFX).filter((x) => !only || x.name === only);
const dir = resolve(PUBLIC_AUDIO, kind);
const tmp = resolve(tmpdir(), 'maps-from-hell-audio-raw', kind); // raw API output: re-encoding never pays twice
mkdirSync(tmp, { recursive: true });
mkdirSync(dir, { recursive: true });

console.log('quota before', await quota());
for (const x of list) {
  const out = resolve(dir, `${x.name}.mp3`);
  if (existsSync(out)) continue;
  if (arg('dry')) {
    console.log('missing', x.name);
    continue;
  }
  const raw = resolve(tmp, `${x.name}.mp3`);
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
  else encode(raw, out, { mono: true, kbps: 64, normalize: true });
  console.log(`${x.name}: ${duration(out)} s, ${Math.round(statSync(out).size / 1024)} KB`);
  console.log('  quota', await quota());
}
