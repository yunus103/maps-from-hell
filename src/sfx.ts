// One-shot sound cues: synthesised (WebAudio, no files) and sampled (public/audio/sfx, ElevenLabs), the synth as fallback.
import { CUE_GAIN, audioOut, audioUrl, fetchBuffer, playSampleBuffer, worldPanner } from './audio';

export type SfxId =
  | 'crack' | 'squish' | 'thud_box' | 'tick' | 'cheer' | 'boo'
  | 'clink' | 'splash' | 'growl' | 'purr' | 'squawk' | 'spin' | 'print'
  | 'bank' | 'chain_up' | 'chain_lost' | 'near_miss' | 'bonus' | 'pop'
  | 'horn' | 'ped_hey' | 'bonk' | 'pigeons' | 'wrench' | 'cash'
  | 'horn_bell' | 'horn_truck' | 'horn_wedding' | 'horn_zurna' | 'horn_cucaracha' | 'horn_mehter'
  | 'horn_vapur' | 'horn_davul' | 'horn_elise';

export type SampleId =
  | 'crunch_light' | 'crunch_heavy' | 'glass_break' | 'cake_splat' | 'horn_tr' | 'tea_clink'
  | 'coin' | 'stamp' | 'whoosh' | 'pigeons_flutter';

// Synth cue played while a sample is still loading (or missing).
const SAMPLE_FALLBACK: Record<SampleId, SfxId> = {
  crunch_light: 'thud_box', crunch_heavy: 'thud_box', glass_break: 'crack', cake_splat: 'squish', horn_tr: 'horn',
  tea_clink: 'wrench', coin: 'cash', stamp: 'thud_box', whoosh: 'near_miss', pigeons_flutter: 'pigeons',
};
// Synth cues that sound better as a sample once it has loaded.
const SYNTH_UPGRADE: Partial<Record<SfxId, SampleId>> = {
  horn: 'horn_tr', pigeons: 'pigeons_flutter', cash: 'coin', squish: 'cake_splat', near_miss: 'whoosh',
};
const SAMPLE_GAIN = 0.8;

const MAX_VOICES = 8;

let ctx: AudioContext | null = null;
let bus: GainNode;
let target: AudioNode; // where cues connect: the bus, or a horn voice while one is being built
let noiseBuf: AudioBuffer;
const ends: number[] = []; // end times of the cues still sounding

function setup(ac: AudioContext, out: AudioNode) {
  ctx = ac;
  bus = ac.createGain();
  bus.gain.value = CUE_GAIN;
  bus.connect(out);
  target = bus;
  noiseBuf = ac.createBuffer(1, ac.sampleRate, ac.sampleRate);
  const ch = noiseBuf.getChannelData(0);
  for (let i = 0; i < ch.length; i++) ch[i] = Math.random() * 2 - 1;
}

// Gain envelope: fast attack to `peak`, exponential decay to silence at t + dur.
function env(ac: AudioContext, t: number, dur: number, peak: number, attack = 0.005): GainNode {
  const g = ac.createGain();
  g.gain.setValueAtTime(0.0001, t);
  g.gain.exponentialRampToValueAtTime(Math.max(peak, 0.0002), t + attack);
  g.gain.exponentialRampToValueAtTime(0.0001, t + dur);
  g.connect(target);
  return g;
}

function tone(type: OscillatorType, f0: number, f1: number, t: number, dur: number, peak: number, attack?: number) {
  const ac = ctx!;
  const o = ac.createOscillator();
  o.type = type;
  o.frequency.setValueAtTime(f0, t);
  if (f1 !== f0) o.frequency.exponentialRampToValueAtTime(f1, t + dur);
  o.connect(env(ac, t, dur, peak, attack));
  o.start(t);
  o.stop(t + dur + 0.02);
  return o;
}

function noise(t: number, dur: number, peak: number, filter: BiquadFilterType, f0: number, f1 = f0, q = 1, attack?: number) {
  const ac = ctx!;
  const src = ac.createBufferSource();
  src.buffer = noiseBuf;
  const bq = ac.createBiquadFilter();
  bq.type = filter;
  bq.Q.value = q;
  bq.frequency.setValueAtTime(f0, t);
  if (f1 !== f0) bq.frequency.exponentialRampToValueAtTime(f1, t + dur);
  src.connect(bq).connect(env(ac, t, dur, peak, attack));
  src.start(t, Math.random() * 0.5);
  src.stop(t + dur + 0.02);
  return bq;
}

const midi = (n: number) => 440 * 2 ** ((n - 69) / 12);

// One horn blast: two oscillators at `f` and `f × ratio` through a low-pass, held flat then cut, so a note reads as a
// horn rather than a synth pluck. vib = vibrato depth as a fraction of f.
function blast(t: number, f: number, dur: number, peak: number, type: OscillatorType = 'square', ratio = 1.006, cutoff = 2000, vib = 0) {
  const ac = ctx!;
  const lp = ac.createBiquadFilter();
  lp.type = 'lowpass';
  lp.frequency.value = cutoff;
  const e = ac.createGain();
  e.gain.setValueAtTime(0.0001, t);
  e.gain.exponentialRampToValueAtTime(peak, t + 0.012);
  e.gain.setValueAtTime(peak, t + Math.max(0.02, dur - 0.035));
  e.gain.exponentialRampToValueAtTime(0.0001, t + dur);
  lp.connect(e).connect(target);
  const lfo = vib > 0 ? ac.createOscillator() : null;
  if (lfo) lfo.frequency.value = 6.5;
  for (const r of [1, ratio]) {
    const o = ac.createOscillator();
    o.type = type;
    o.frequency.value = f * r;
    if (lfo) {
      const depth = ac.createGain();
      depth.gain.value = f * r * vib;
      lfo.connect(depth).connect(o.frequency);
    }
    o.connect(lp);
    o.start(t);
    o.stop(t + dur + 0.02);
  }
  lfo?.start(t);
  lfo?.stop(t + dur + 0.02);
}

// Plays [midi note, length] in sequence with a short gap after each; returns the total length.
function tune(t: number, notes: [number, number][], play: (t: number, f: number, dur: number) => void, gap = 0.03): number {
  let at = t;
  for (const [n, dur] of notes) {
    play(at, midi(n), dur);
    at += dur + gap;
  }
  return at - t;
}

// Each cue returns its length in seconds.
const CUES: Record<SfxId, (t: number, g: number, pitch: number) => number> = {
  // Glass/egg shell: bright burst and a few tiny cracks after it.
  crack(t, g) {
    noise(t, 0.09, 0.5 * g, 'highpass', 2500);
    for (const dt of [0.035, 0.07, 0.12]) noise(t + dt, 0.025, 0.3 * g, 'bandpass', 4200 + Math.random() * 1500, undefined, 6);
    tone('square', 1800, 900, t, 0.05, 0.06 * g);
    return 0.16;
  },
  // Glasses in a tray: a few bright rings. Lower `pitch` = more of them are cracked: lower, shorter, more rattle.
  clink(t, g, pitch) {
    for (const [dt, f] of [[0, 2300], [0.05, 3100], [0.12, 2650], [0.2, 3500]]) {
      const at = f * pitch * (0.96 + Math.random() * 0.08);
      tone('sine', at, at, t + dt, 0.1 + 0.4 * pitch * pitch, 0.12 * g);
      tone('sine', at * 2.4, at * 2.4, t + dt, 0.12 * pitch, 0.05 * g);
    }
    if (pitch < 0.95) noise(t + 0.03, 0.16, 0.35 * g * (1.2 - pitch), 'bandpass', 3600, undefined, 3);
    return 0.6;
  },
  splash(t, g) {
    noise(t, 0.3, 0.3 * g, 'bandpass', 700, 2200, 1.2, 0.03);
    for (const dt of [0.16, 0.24, 0.34]) tone('sine', 500 + Math.random() * 500, 1300, t + dt, 0.07, 0.12 * g);
    return 0.42;
  },
  // A cat's warning: a low throat rattle under a hiss.
  growl(t, g) {
    for (let i = 0; i < 16; i++) tone('sawtooth', 118 + i * 3, 95, t + i * 0.035, 0.04, 0.12 * g, 0.004);
    noise(t + 0.45, 0.45, 0.22 * g, 'highpass', 3200, 2400, 1, 0.08);
    return 0.95;
  },
  purr(t, g) {
    for (let i = 0; i < 30; i++) tone('triangle', i % 15 < 8 ? 62 : 52, 46, t + i * 0.042, 0.045, 0.3 * g, 0.01);
    return 1.3;
  },
  squawk(t, g) {
    tone('sawtooth', 1500, 820, t, 0.14, 0.14 * g, 0.01);
    tone('square', 1050, 1750, t + 0.16, 0.1, 0.08 * g, 0.01);
    tone('sawtooth', 1750, 700, t + 0.26, 0.2, 0.14 * g, 0.01);
    noise(t, 0.4, 0.1 * g, 'bandpass', 2600, 1700, 2);
    return 0.48;
  },
  // A washing machine winding up to its spin.
  spin(t, g) {
    tone('sawtooth', 48, 210, t, 2.6, 0.12 * g, 0.4);
    tone('triangle', 96, 420, t, 2.6, 0.1 * g, 0.4);
    for (let i = 0, at = 0.2; at < 2.4; i++, at += Math.max(0.07, 0.24 - i * 0.014)) tone('sine', 90, 55, t + at, 0.07, 0.25 * g);
    return 2.6;
  },
  print(t, g) {
    for (let i = 0; i < 5; i++) {
      noise(t + i * 0.13, 0.09, 0.2 * g, 'bandpass', i % 2 ? 1500 : 1900, undefined, 5);
      tone('square', i % 2 ? 520 : 640, i % 2 ? 640 : 520, t + i * 0.13, 0.09, 0.035 * g);
    }
    return 0.7;
  },
  // Cream giving way: wet low-passed sweep plus a sagging tone.
  squish(t, g) {
    noise(t, 0.28, 0.35 * g, 'lowpass', 1400, 250, 4, 0.03);
    tone('sine', 320, 110, t, 0.25, 0.18 * g, 0.03);
    return 0.3;
  },
  // Box sliding into the door: body thud and a rattle.
  thud_box(t, g) {
    tone('sine', 120, 50, t, 0.28, 0.5 * g);
    noise(t, 0.12, 0.35 * g, 'lowpass', 500);
    noise(t + 0.08, 0.04, 0.2 * g, 'bandpass', 900, undefined, 3);
    noise(t + 0.15, 0.04, 0.14 * g, 'bandpass', 800, undefined, 3);
    return 0.3;
  },
  tick(t, g) {
    tone('square', 2400, 2400, t, 0.03, 0.08 * g, 0.001);
    noise(t, 0.02, 0.12 * g, 'highpass', 5000);
    return 0.04;
  },
  // Small crowd swell under a rising arpeggio.
  cheer(t, g) {
    noise(t, 0.9, 0.22 * g, 'bandpass', 1300, 1700, 0.8, 0.2);
    [523, 659, 784, 1047].forEach((f, i) => tone('triangle', f, f, t + i * 0.07, 0.35, 0.16 * g));
    return 0.95;
  },
  // Disappointed crowd: detuned low saws sagging in pitch.
  boo(t, g) {
    const ac = ctx!;
    const lp = ac.createBiquadFilter();
    lp.type = 'lowpass';
    lp.frequency.value = 650;
    lp.connect(env(ac, t, 1.0, 0.3 * g, 0.12));
    for (const f of [138, 151, 166, 182]) {
      const o = ac.createOscillator();
      o.type = 'sawtooth';
      o.frequency.setValueAtTime(f, t);
      o.frequency.linearRampToValueAtTime(f * 0.8, t + 1.0);
      o.connect(lp);
      o.start(t);
      o.stop(t + 1.05);
    }
    return 1.05;
  },
  // Two-note chime.
  bank(t, g) {
    tone('sine', 880, 880, t, 0.35, 0.22 * g);
    tone('sine', 1760, 1760, t, 0.2, 0.06 * g);
    tone('sine', 1319, 1319, t + 0.11, 0.55, 0.24 * g);
    tone('sine', 2638, 2638, t + 0.11, 0.3, 0.06 * g);
    return 0.7;
  },
  chain_up(t, g) {
    tone('square', 520, 1100, t, 0.11, 0.09 * g);
    tone('sine', 1100, 1300, t + 0.08, 0.1, 0.12 * g);
    return 0.2;
  },
  chain_lost(t, g) {
    const bq = noise(t, 0.45, 0.08 * g, 'lowpass', 900, 200);
    bq.Q.value = 2;
    tone('sawtooth', 620, 110, t, 0.5, 0.16 * g);
    return 0.5;
  },
  // Whoosh: band-pass sweep up then down.
  near_miss(t, g) {
    const bq = noise(t, 0.45, 0.45 * g, 'bandpass', 400, 400, 1.5, 0.12);
    bq.frequency.exponentialRampToValueAtTime(2600, t + 0.18);
    bq.frequency.exponentialRampToValueAtTime(500, t + 0.45);
    return 0.45;
  },
  bonus(t, g) {
    [660, 880, 1100, 1320].forEach((f, i) => tone('triangle', f, f, t + i * 0.05, 0.18, 0.15 * g));
    return 0.35;
  },
  // Exhaust backfire: a low-passed bang over a short body thump and a sharp crack; each one pitched a little apart.
  pop(t, g) {
    const k = 0.8 + Math.random() * 0.4;
    noise(t, 0.1, 0.6 * g, 'lowpass', 2600 * k, 280, 1.2, 0.002);
    tone('sine', 150 * k, 45, t, 0.13, 0.5 * g, 0.002);
    noise(t, 0.025, 0.22 * g, 'highpass', 3500);
    return 0.14;
  },
  // Two detuned squares, a little nasal.
  horn(t, g) {
    const ac = ctx!;
    const lp = ac.createBiquadFilter();
    lp.type = 'lowpass';
    lp.frequency.value = 1800;
    const e = ac.createGain();
    e.gain.setValueAtTime(0.0001, t);
    e.gain.exponentialRampToValueAtTime(0.12 * g, t + 0.01);
    e.gain.setValueAtTime(0.12 * g, t + 0.27);
    e.gain.exponentialRampToValueAtTime(0.0001, t + 0.32);
    lp.connect(e).connect(target);
    for (const f of [415, 498]) {
      const o = ac.createOscillator();
      o.type = 'square';
      o.frequency.value = f;
      o.connect(lp);
      o.start(t);
      o.stop(t + 0.33);
    }
    return 0.33;
  },
  // "Hey!": a voiced saw through two formant filters, pitch up then down.
  ped_hey(t, g) {
    const ac = ctx!;
    const o = ac.createOscillator();
    o.type = 'sawtooth';
    const f0 = 200 + Math.random() * 120;
    o.frequency.setValueAtTime(f0, t);
    o.frequency.linearRampToValueAtTime(f0 * 1.35, t + 0.08);
    o.frequency.linearRampToValueAtTime(f0 * 1.1, t + 0.26);
    const e = env(ac, t, 0.28, 0.22 * g, 0.02);
    for (const [f, q] of [[650, 6], [1900, 9]]) {
      const bq = ac.createBiquadFilter();
      bq.type = 'bandpass';
      bq.frequency.value = f;
      bq.Q.value = q;
      o.connect(bq).connect(e);
    }
    noise(t, 0.05, 0.08 * g, 'bandpass', 2500, undefined, 2); // the "h"
    o.start(t);
    o.stop(t + 0.3);
    return 0.3;
  },
  // Cartoon boing: a sine wobbling down, plus a soft thump.
  bonk(t, g) {
    const ac = ctx!;
    const o = ac.createOscillator();
    o.type = 'sine';
    o.frequency.setValueAtTime(420, t);
    o.frequency.exponentialRampToValueAtTime(160, t + 0.5);
    const lfo = ac.createOscillator();
    lfo.frequency.value = 14;
    const depth = ac.createGain();
    depth.gain.setValueAtTime(70, t);
    depth.gain.exponentialRampToValueAtTime(5, t + 0.5);
    lfo.connect(depth).connect(o.frequency);
    o.connect(env(ac, t, 0.55, 0.28 * g));
    o.start(t);
    lfo.start(t);
    o.stop(t + 0.56);
    lfo.stop(t + 0.56);
    tone('sine', 110, 50, t, 0.15, 0.3 * g);
    return 0.56;
  },
  // Wing flutter: noise chopped by a fast square LFO.
  pigeons(t, g) {
    const ac = ctx!;
    const src = ac.createBufferSource();
    src.buffer = noiseBuf;
    const bq = ac.createBiquadFilter();
    bq.type = 'bandpass';
    bq.frequency.value = 1400;
    bq.Q.value = 1.2;
    const chop = ac.createGain();
    chop.gain.value = 0.5;
    const lfo = ac.createOscillator();
    lfo.type = 'square';
    lfo.frequency.setValueAtTime(19, t);
    lfo.frequency.linearRampToValueAtTime(13, t + 0.7);
    const lfoAmt = ac.createGain();
    lfoAmt.gain.value = 0.5;
    lfo.connect(lfoAmt).connect(chop.gain);
    src.connect(bq).connect(chop).connect(env(ac, t, 0.75, 0.4 * g, 0.03));
    src.start(t, Math.random() * 0.2);
    lfo.start(t);
    src.stop(t + 0.77);
    lfo.stop(t + 0.77);
    return 0.77;
  },
  // Metal clinks: inharmonic partials, quick decay.
  wrench(t, g) {
    for (const [dt, f] of [[0, 2300], [0.11, 3100]]) {
      tone('sine', f, f, t + dt, 0.16, 0.14 * g, 0.001);
      tone('sine', f * 1.51, f * 1.51, t + dt, 0.1, 0.07 * g, 0.001);
      noise(t + dt, 0.015, 0.1 * g, 'highpass', 6000);
    }
    return 0.28;
  },
  // Novelty horns (garage cosmetics).
  // Ring-ring: a few fast clapper hits on two inharmonic partials, twice.
  horn_bell(t, g) {
    for (const burst of [0, 0.26]) {
      for (let i = 0; i < 4; i++) {
        const at = t + burst + i * 0.045;
        tone('sine', 2650, 2650, at, 0.22, 0.12 * g, 0.001);
        tone('sine', 4120, 4120, at, 0.12, 0.05 * g, 0.001);
      }
    }
    return 0.6;
  },
  // Air horn: two low saws a minor third apart, sagging in at the start.
  horn_truck(t, g) {
    const ac = ctx!;
    const lp = ac.createBiquadFilter();
    lp.type = 'lowpass';
    lp.frequency.value = 1300;
    lp.connect(env(ac, t, 1.05, 0.2 * g, 0.04));
    for (const f of [147, 175, 220]) {
      const o = ac.createOscillator();
      o.type = 'sawtooth';
      o.frequency.setValueAtTime(f * 0.94, t);
      o.frequency.exponentialRampToValueAtTime(f, t + 0.12);
      o.connect(lp);
      o.start(t);
      o.stop(t + 1.08);
    }
    return 1.08;
  },
  // The wedding-convoy rhythm every Istanbul street knows: dıt dıt dıııt, dıt dıt dıt.
  horn_wedding(t, g) {
    const hits: [number, number][] = [[0, 0.12], [0.18, 0.12], [0.36, 0.45], [0.95, 0.11], [1.12, 0.11], [1.29, 0.3]];
    for (const [at, dur] of hits) blast(t + at, 415, dur, 0.11 * g, 'square', 1.2, 1800);
    return 1.6;
  },
  // Zurna: a nasal reed line up and down the Hicaz scale, with vibrato.
  horn_zurna(t, g) {
    const notes: [number, number][] = [[74, 0.11], [75, 0.11], [78, 0.11], [79, 0.11], [81, 0.22], [79, 0.11], [78, 0.11], [75, 0.11], [74, 0.38]];
    return tune(t, notes, (at, f, dur) => blast(at, f, dur, 0.07 * g, 'sawtooth', 1.004, 3200, 0.012), 0.02);
  },
  // The public-domain folk tune's opening, on a melody horn.
  horn_cucaracha(t, g) {
    const notes: [number, number][] = [[67, 0.11], [67, 0.11], [67, 0.11], [72, 0.36], [76, 0.3], [67, 0.11], [67, 0.11], [67, 0.11], [72, 0.36], [76, 0.3]];
    return tune(t, notes, (at, f, dur) => blast(at, f, dur, 0.09 * g, 'square', 1.004, 2200), 0.035);
  },
  // Marching-band flourish: a big drum on the beat under a brassy harmonic-minor phrase.
  horn_mehter(t, g) {
    for (const at of [0, 0.42, 0.84, 1.26]) {
      tone('sine', 90, 45, t + at, 0.3, 0.45 * g);
      noise(t + at, 0.08, 0.2 * g, 'lowpass', 600);
    }
    noise(t, 0.6, 0.12 * g, 'highpass', 5000); // zil (cymbal)
    const notes: [number, number][] = [[69, 0.38], [69, 0.17], [72, 0.17], [71, 0.17], [69, 0.17], [68, 0.17], [69, 0.5]];
    return Math.max(1.6, tune(t, notes, (at, f, dur) => blast(at, f, dur, 0.06 * g, 'sawtooth', 1.005, 1700, 0.006), 0.04));
  },
  // A ferry leaving the pier: one long reedy blast that takes a moment to find its pitch, and two gulls about it.
  horn_vapur(t, g) {
    const ac = ctx!;
    const lp = ac.createBiquadFilter();
    lp.type = 'lowpass';
    lp.frequency.setValueAtTime(260, t);
    lp.frequency.exponentialRampToValueAtTime(950, t + 0.25);
    lp.frequency.setValueAtTime(950, t + 1.35);
    lp.frequency.exponentialRampToValueAtTime(240, t + 1.75);
    const e = ac.createGain();
    e.gain.setValueAtTime(0.0001, t);
    e.gain.exponentialRampToValueAtTime(0.2 * g, t + 0.14);
    e.gain.setValueAtTime(0.2 * g, t + 1.35);
    e.gain.exponentialRampToValueAtTime(0.0001, t + 1.8);
    lp.connect(e).connect(target);
    for (const [f, type] of [[104, 'sawtooth'], [104.7, 'sawtooth'], [156, 'sawtooth'], [52, 'triangle']] as const) {
      const o = ac.createOscillator();
      o.type = type;
      o.frequency.setValueAtTime(f * 0.86, t);
      o.frequency.exponentialRampToValueAtTime(f, t + 0.22);
      o.frequency.setValueAtTime(f, t + 1.35);
      o.frequency.exponentialRampToValueAtTime(f * 0.93, t + 1.8);
      o.connect(lp);
      o.start(t);
      o.stop(t + 1.82);
    }
    noise(t, 1.7, 0.035 * g, 'bandpass', 900, 700, 0.8, 0.15); // steam
    for (const [at, k] of [[1.3, 1], [1.62, 1.12], [1.86, 0.94]]) {
      tone('sawtooth', 1250 * k, 1900 * k, t + at, 0.07, 0.035 * g, 0.012);
      tone('sawtooth', 1900 * k, 980 * k, t + at + 0.06, 0.17, 0.045 * g, 0.012);
    }
    return 2.1;
  },
  // The man who wakes the street before dawn: the mallet's deep "düm", the thin stick's "tek".
  horn_davul(t, g) {
    const dum = (at: number, k = 1) => {
      tone('sine', 118, 52, at, 0.34, 0.55 * g * k, 0.003);
      tone('triangle', 210, 90, at, 0.12, 0.16 * g * k, 0.002);
      noise(at, 0.05, 0.28 * g * k, 'lowpass', 900);
    };
    const tek = (at: number, k = 1) => {
      noise(at, 0.06, 0.4 * g * k, 'bandpass', 2300, 1500, 1.6, 0.001);
      tone('triangle', 420, 300, at, 0.07, 0.16 * g * k, 0.001);
    };
    const beat = 0.2;
    for (const at of [0, 3, 4, 8]) dum(t + at * beat, at === 8 ? 1.15 : 1);
    for (const at of [1, 1.5, 2, 5, 6, 6.5, 7]) tek(t + at * beat, at % 1 ? 0.65 : 1);
    return 8 * beat + 0.4;
  },
  // Für Elise on a two-lira chip, as every small lorry here plays it going backwards; then the beeper has its say.
  horn_elise(t, g) {
    const notes: [number, number][] = [[76, 0.12], [75, 0.12], [76, 0.12], [75, 0.12], [76, 0.12], [71, 0.12], [74, 0.12], [72, 0.12], [69, 0.36]];
    const len = tune(t, notes, (at, f, dur) => blast(at, f, dur, 0.055 * g, 'square', 2.003, 5200), 0.02);
    for (const at of [0.08, 0.38]) blast(t + len + at, 1180, 0.17, 0.05 * g, 'square', 1, 3000);
    return len + 0.6;
  },
  // Cha-ching: drawer rattle then two bells.
  cash(t, g) {
    noise(t, 0.08, 0.25 * g, 'highpass', 3000);
    tone('sine', 1568, 1568, t + 0.07, 0.5, 0.18 * g, 0.002);
    tone('sine', 2093, 2093, t + 0.13, 0.6, 0.18 * g, 0.002);
    tone('sine', 4186, 4186, t + 0.13, 0.25, 0.04 * g, 0.002);
    return 0.75;
  },
};

const samples = new Map<SampleId, AudioBuffer | null>(); // null = loading or failed

// Starts loading every sample; playSfx also does this on its first call.
export function preloadSfx() {
  if (samples.size) return;
  for (const id of Object.keys(SAMPLE_FALLBACK) as SampleId[]) {
    samples.set(id, null);
    fetchBuffer(audioUrl(`sfx/${id}.mp3`)).then((b) => samples.set(id, b));
  }
}

const isSample = (id: SfxId | SampleId): id is SampleId => id in SAMPLE_FALLBACK;

export function playSfx(id: SfxId | SampleId, gain = 1, pitch = 1, to?: AudioNode): void {
  const o = audioOut();
  if (!o) return;
  if (ctx !== o.ac) setup(o.ac, o.out);
  preloadSfx();
  const t = o.ac.currentTime;
  for (let i = ends.length - 1; i >= 0; i--) if (ends[i] <= t) ends.splice(i, 1);
  if (ends.length >= MAX_VOICES) return;
  const sample = isSample(id) ? id : SYNTH_UPGRADE[id];
  const buf = sample && samples.get(sample);
  if (buf) {
    playSampleBuffer(buf, gain * SAMPLE_GAIN * (to ? 1 : CUE_GAIN), false, to);
    ends.push(t + buf.duration);
    return;
  }
  const synth = isSample(id) ? SAMPLE_FALLBACK[id] : id;
  if (to) target = to;
  ends.push(t + CUES[synth](t, gain, pitch));
  target = bus;
}

/** What the cues above are made of, for one that only a single screen needs. `make` gets the time to start at. */
export interface CueKit { tone: typeof tone; noise: typeof noise; blast: typeof blast }
export function playCue(make: (t: number, kit: CueKit) => void, to?: AudioNode) {
  const o = audioOut();
  if (!o) return;
  if (ctx !== o.ac) setup(o.ac, o.out);
  target = to ?? bus;
  make(o.ac.currentTime, { tone, noise, blast });
  target = bus;
}

// A cue placed in the world at (x, z) (pedestrian shouts): heard from the listener audio.ts setListener() moves.
export function playSfxAt(id: SfxId | SampleId, x: number, z: number, gain = 1): void {
  const o = audioOut();
  if (!o) return;
  if (ctx !== o.ac) setup(o.ac, o.out);
  preloadSfx();
  const t = o.ac.currentTime;
  for (let i = ends.length - 1; i >= 0; i--) if (ends[i] <= t) ends.splice(i, 1);
  if (ends.length >= MAX_VOICES) return;
  const pan = worldPanner(o.ac, x, z, bus);
  const sample = isSample(id) ? id : SYNTH_UPGRADE[id];
  const buf = sample && samples.get(sample);
  if (buf) {
    const src = o.ac.createBufferSource();
    src.buffer = buf;
    const g = o.ac.createGain();
    g.gain.value = gain * SAMPLE_GAIN;
    src.connect(g).connect(pan);
    src.start(t);
    ends.push(t + buf.duration);
    return;
  }
  target = pan; // synth cues connect to `target`
  ends.push(t + CUES[isSample(id) ? SAMPLE_FALLBACK[id] : id](t, gain, 1));
  target = bus;
}

// ---------- Player horn ----------
// Press starts it at once and release ends it. The stock and truck horns hold a tone for as long as the button is
// down; novelty horns play their phrase through, and a new press cuts the old one and starts over.

const HORN_TAP_MIN = 0.08; // s: a quick tap still sounds as a short "tak"
const HORN_RELEASE = 0.04; // s
const HORN_CUT = 0.015; // s, fade of a voice cut by a new press

type HornVoice = { gain: GainNode; release: ((t: number) => void) | null; minEnd: number };
let hornVoice: HornVoice | null = null;

// Held tone: oscillators at `freqs` through a low-pass and a nasal band boost; returns its release.
function heldHorn(t: number, out: GainNode, freqs: number[], type: OscillatorType, peak: number, cutoff: number, sag: number) {
  const ac = ctx!;
  const lp = ac.createBiquadFilter();
  lp.type = 'lowpass';
  lp.frequency.value = cutoff;
  const nasal = ac.createBiquadFilter();
  nasal.type = 'peaking';
  nasal.frequency.value = 1100;
  nasal.Q.value = 1.2;
  nasal.gain.value = 6;
  const e = ac.createGain();
  e.gain.setValueAtTime(0.0001, t);
  e.gain.exponentialRampToValueAtTime(peak, t + 0.008);
  lp.connect(nasal).connect(e).connect(out);
  const oscs = freqs.map((f) => {
    const o = ac.createOscillator();
    o.type = type;
    o.frequency.setValueAtTime(f * sag, t);
    o.frequency.exponentialRampToValueAtTime(f, t + 0.06);
    o.connect(lp);
    o.start(t);
    return o;
  });
  return (at: number) => {
    e.gain.cancelScheduledValues(at);
    e.gain.setValueAtTime(peak, at);
    e.gain.exponentialRampToValueAtTime(0.0001, at + HORN_RELEASE);
    for (const o of oscs) o.stop(at + HORN_RELEASE + 0.02);
  };
}

// Stock: the dual-tone city-car horn (a major third). Truck: a low air-horn chord that sags in.
const HELD: Partial<Record<SfxId | SampleId, (t: number, out: GainNode) => (at: number) => void>> = {
  horn_tr: (t, out) => heldHorn(t, out, [415, 523], 'square', 0.1, 2400, 0.97),
  horn: (t, out) => heldHorn(t, out, [415, 523], 'square', 0.1, 2400, 0.97),
  horn_truck: (t, out) => heldHorn(t, out, [147, 175, 220], 'sawtooth', 0.18, 1300, 0.94),
};

export function hornDown(id: SfxId | SampleId) {
  const o = audioOut();
  if (!o) return;
  if (ctx !== o.ac) setup(o.ac, o.out);
  const t = o.ac.currentTime;
  if (hornVoice) {
    hornVoice.release?.(t);
    const old = hornVoice.gain;
    old.gain.setTargetAtTime(0, t, HORN_CUT / 3);
    setTimeout(() => old.disconnect(), 200);
  }
  const gain = o.ac.createGain();
  gain.connect(bus);
  const held = HELD[id];
  if (held) {
    hornVoice = { gain, release: held(t, gain), minEnd: t + HORN_TAP_MIN };
    return;
  }
  target = gain;
  const len = CUES[isSample(id) ? SAMPLE_FALLBACK[id] : id](t, 1, 1);
  target = bus;
  hornVoice = { gain, release: null, minEnd: t };
  setTimeout(() => gain.disconnect(), (len + 0.5) * 1000);
}

export function hornUp() {
  if (!hornVoice?.release || !ctx) return;
  hornVoice.release(Math.max(ctx.currentTime, hornVoice.minEnd));
  hornVoice.release = null;
}
