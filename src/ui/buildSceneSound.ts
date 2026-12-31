// The scrapyard's and the workshop's noises, synthesised like the rest of the cues (sfx.ts), and the voice clips of the lines.
import { audioUrl, decodeBuffer, playVoiceBuffer, sceneMix, startEngineVoice, type EngineVoice, type SceneMix } from '../audio';
import { getLang } from '../game/lang';
import { clipName, type BleepList } from '../game/swears';
import { clipHash } from '../game/voice';
import { settings } from '../settings';
import { playCue, playSfx, type CueKit } from '../sfx';
import { clipBytes, fetchVoiceManifest } from '../voiceClips';
import type { EngineSound } from '../game/vehicles';
import type { SceneLine } from './buildSceneLines';

const rnd = (a: number, b: number) => a + Math.random() * (b - a);

// Struck sheet metal: partials that do not belong together, each dying at its own pace.
function clang({ tone, noise }: CueKit, t: number, f: number, dur: number, gain: number) {
  for (const [k, g] of [[1, 1], [1.47, 0.7], [2.09, 0.55], [2.76, 0.4], [3.94, 0.25]] as const) tone('sine', f * k * 1.01, f * k, t, dur / Math.sqrt(k), 0.16 * g * gain, 0.001);
  noise(t, 0.03, 0.5 * gain, 'bandpass', f * 4, undefined, 0.8, 0.001);
}
const thud = ({ tone, noise }: CueKit, t: number, gain: number) => {
  tone('sine', 95, 34, t, 0.5, 0.75 * gain, 0.003);
  noise(t, 0.28, 0.6 * gain, 'lowpass', 900, 120, 1, 0.002);
};
// A dry hinge or a chain under load: a rough tone that wanders.
const creak = ({ tone }: CueKit, t: number, from: number, to: number, dur: number, gain: number) => {
  const n = Math.round(dur * 26);
  for (let i = 0; i < n; i++) {
    const k = i / n;
    const f = from + (to - from) * k + Math.sin(k * 9) * from * 0.08;
    tone('sawtooth', f * rnd(0.97, 1.03), f * 0.86, t + k * dur + rnd(0, 0.012), 0.05, 0.05 * gain * Math.sin(Math.PI * Math.min(1, k * 1.1 + 0.05)), 0.004);
  }
};

const CUES = {
  gulls({ tone }, t) {
    for (const [at, k] of [[0, 1], [0.26, 1.1], [0.5, 1.06], [0.72, 0.95], [1.9, 1.2], [2.12, 1.1]]) {
      tone('sawtooth', 1150 * k, 1800 * k, t + at, 0.07, 0.03, 0.012);
      tone('sawtooth', 1800 * k, 900 * k, t + at + 0.06, 0.17, 0.035, 0.012);
    }
  },
  // The crane's motor, winding down as the load comes to rest.
  crane({ tone, noise }, t) {
    tone('sawtooth', 58, 74, t, 3.6, 0.10, 0.5);
    tone('square', 116.5, 148, t, 3.6, 0.03, 0.5);
    noise(t, 3.6, 0.05, 'bandpass', 420, 520, 2, 0.4);
    for (let at = 0.1; at < 3.3; at += rnd(0.16, 0.24)) noise(t + at, 0.03, rnd(0.03, 0.08), 'bandpass', rnd(1800, 2900), undefined, 9, 0.001);
  },
  letGo(kit, t) {
    clang(kit, t, 420, 0.5, 0.7);
    kit.noise(t, 0.09, 0.25, 'highpass', 2400);
  },
  // A tonne of car, half a metre, two concrete blocks.
  drop(kit, t) {
    thud(kit, t, 1);
    clang(kit, t + 0.01, 210, 1.2, 0.9);
    for (let i = 0; i < 9; i++) kit.noise(t + 0.05 + i * 0.045 + rnd(0, 0.03), 0.03, 0.2 * (1 - i / 10), 'bandpass', rnd(900, 3200), undefined, 5, 0.001);
  },
  tink({ tone }, t) {
    for (const [at, g] of [[0, 1], [0.19, 0.55], [0.3, 0.35], [0.37, 0.2]]) {
      tone('sine', 3150, 3120, t + at, 0.22, 0.12 * g, 0.001);
      tone('sine', 5230, 5200, t + at, 0.1, 0.06 * g, 0.001);
    }
  },
  pop({ tone }, t) {
    tone('sine', 420, 880, t, 0.09, 0.16, 0.004);
    tone('sine', 880, 1175, t + 0.08, 0.14, 0.12, 0.004);
  },
  groan: (kit, t) => creak(kit, t, 240, 170, 1.5, 1),
  chain({ noise, tone }, t) {
    for (let i = 0; i < 10; i++) {
      const at = t + i * 0.07 + rnd(0, 0.04);
      noise(at, 0.025, rnd(0.06, 0.16), 'bandpass', rnd(2600, 4600), undefined, 8, 0.001);
      tone('sine', rnd(2900, 4300), 2800, at, 0.05, 0.03, 0.001);
    }
  },
  roll({ noise }, t) {
    noise(t, 0.9, 0.16, 'lowpass', 260, 420, 2, 0.2);
    noise(t + 0.1, 0.7, 0.05, 'bandpass', 900, 700, 3, 0.2);
  },
  hop(kit, t) {
    kit.tone('sine', 150, 70, t, 0.16, 0.45, 0.002);
    clang(kit, t, 640, 0.3, 0.45);
  },
  // An impact wrench.
  gun({ noise, tone }, t) {
    for (let i = 0; i < 13; i++) {
      const at = t + i * 0.033;
      noise(at, 0.022, 0.32, 'bandpass', 1900 + (i % 3) * 260, undefined, 2.5, 0.001);
      tone('square', 210, 160, at, 0.02, 0.10, 0.001);
    }
    noise(t, 0.5, 0.08, 'highpass', 5200, undefined, 1, 0.03);
  },
  scrape({ noise }, t) {
    noise(t, 0.45, 0.30, 'bandpass', 620, 380, 1.6, 0.05);
    noise(t, 0.42, 0.10, 'highpass', 3000, undefined, 1, 0.08);
  },
  settle(kit, t) {
    thud(kit, t, 0.8);
    creak(kit, t + 0.1, 520, 380, 0.4, 0.8);
    creak(kit, t + 0.55, 430, 360, 0.3, 0.5);
  },
  click({ noise, tone }, t) {
    noise(t, 0.02, 0.4, 'bandpass', 3000, undefined, 3, 0.001);
    tone('square', 900, 500, t + 0.05, 0.02, 0.10, 0.001);
  },
  // Rr, rr, rr: the starter turns the engine over and tires a little.
  starter({ tone, noise }, t) {
    for (let i = 0; i < 7; i++) {
      const at = t + i * 0.155 * (1 + i * 0.035);
      const f = 96 - i * 4;
      tone('sawtooth', f * 0.72, f * 1.3, at, 0.14, 0.17, 0.02);
      tone('square', f * 2.9, f * 4.2, at, 0.12, 0.035, 0.02);
      noise(at, 0.1, 0.10, 'bandpass', 700, 1100, 2, 0.02);
    }
  },
  cough(kit, t) {
    kit.noise(t, 0.2, 0.7, 'lowpass', 1300, 160, 1.4, 0.003);
    kit.tone('sine', 120, 38, t, 0.24, 0.6, 0.003);
    kit.noise(t + 0.2, 0.5, 0.10, 'lowpass', 700, 200, 1, 0.05);
  },
  bang(kit, t) {
    kit.noise(t, 0.12, 0.8, 'lowpass', 2800, 260, 1.2, 0.002);
    kit.tone('sine', 160, 42, t, 0.16, 0.65, 0.002);
    kit.noise(t, 0.03, 0.3, 'highpass', 3500, undefined, 1, 0.001);
  },
  // Spanners on their nails.
  rattle({ tone, noise }, t) {
    for (let i = 0; i < 26; i++) {
      const at = t + i * 0.045 + rnd(0, 0.03);
      const f = rnd(2100, 4400);
      tone('sine', f, f, at, 0.07, 0.045 * (1 - i / 40), 0.001);
      noise(at, 0.012, 0.06 * (1 - i / 40), 'highpass', 5000, undefined, 1, 0.001);
    }
  },
  shake({ noise, tone }, t) {
    for (let i = 0; i < 6; i++) {
      noise(t + i * 0.1, 0.02, 0.22, 'bandpass', 2600 + (i % 2) * 700, undefined, 6, 0.001);
      tone('sine', 1900, 1500, t + i * 0.1, 0.03, 0.05, 0.001);
    }
  },
  spray({ noise }, t) {
    for (let i = 0; i < 7; i++) { // a stroke up, a stroke down, as the gun goes
      noise(t + i * 0.42, 0.85, 0.20, 'highpass', 3600, 4300, 0.8, 0.08);
      noise(t + i * 0.42, 0.85, 0.10, 'bandpass', 1500, 1900, 1.4, 0.10);
    }
  },
  shine({ tone }, t) {
    [1319, 1760, 2217, 2637].forEach((f, i) => tone('sine', f, f, t + i * 0.09, 0.9, 0.07, 0.01));
  },
  weld({ noise, tone }, t) {
    for (let i = 0; i < 11; i++) {
      const at = t + i * 0.052 + rnd(0, 0.03);
      noise(at, rnd(0.02, 0.06), rnd(0.14, 0.4), 'highpass', rnd(1800, 3600), undefined, 1, 0.001);
      tone('sawtooth', 100, 98, at, 0.05, 0.10, 0.002);
    }
  },
  // An engine finding its mounts, and the chain it hung on falling slack.
  clunk(kit, t) {
    thud(kit, t, 1);
    clang(kit, t, 128, 1.1, 1.3);
    clang(kit, t + 0.07, 215, 0.6, 0.6);
    for (let i = 0; i < 8; i++) kit.noise(t + 0.09 + i * 0.05 + rnd(0, 0.03), 0.025, 0.3 * (1 - i / 9), 'bandpass', rnd(2600, 4400), undefined, 8, 0.001);
    creak(kit, t + 0.12, 330, 240, 0.45, 1.4);
  },
  lid(kit, t) {
    clang(kit, t, 330, 0.3, 0.8);
    kit.noise(t, 0.10, 0.5, 'lowpass', 1500, 240, 1, 0.002);
  },
  // Down it comes, away it rolls, and round and round until it lies.
  hubcap(kit, t) {
    clang(kit, t, 760, 0.5, 0.55);
    kit.noise(t + 0.1, 1.05, 0.10, 'bandpass', 1500, 1900, 5, 0.1);
    for (let at = 1.12, step = 0.135; at < 2.45; at += step, step *= 0.91) clang(kit, t + at, 700 + at * 90, 0.12, 0.30 * (2.6 - at) / 1.5);
  },
  mount(kit, t) {
    thud(kit, t, 0.7);
    clang(kit, t, 300, 0.9, 1);
  },
  // An empty oil drum that has been rammed out of the picture, and where it lands.
  drum(kit, t) {
    clang(kit, t, 190, 1.3, 1.5);
    thud(kit, t, 0.7);
    for (const [at, f, g] of [[0.95, 230, 0.7], [1.25, 250, 0.45], [1.47, 215, 0.3], [1.62, 240, 0.2]] as const) clang(kit, t + at, f, 0.5, g);
    kit.noise(t + 1.6, 0.9, 0.06, 'bandpass', 420, 300, 3, 0.1);
  },
  ratchet({ noise }, t) {
    for (let i = 0; i < 9; i++) noise(t + i * 0.055, 0.015, 0.24, 'bandpass', 3300, undefined, 5, 0.001);
  },
  glasses({ tone }, t) {
    for (let i = 0; i < 34; i++) {
      const f = [2300, 3100, 2650, 3500][i % 4] * rnd(0.98, 1.02);
      tone('sine', f, f, t + i * 0.047 + rnd(0, 0.02), 0.09, 0.05, 0.001);
    }
  },
  flutter({ noise }, t) {
    for (let i = 0; i < 16; i++) noise(t + i * 0.085 + rnd(0, 0.05), 0.05, 0.10 * (1 - i / 20), 'bandpass', rnd(1500, 2600), 900, 1.2, 0.01);
  },
  jingle({ tone }, t) {
    for (const [at, f] of [[0, 3900], [0.07, 4700], [0.16, 3500], [0.3, 4400], [0.42, 5200], [0.62, 4100]]) {
      tone('sine', f, f, t + at, 0.28, 0.07, 0.001);
      tone('sine', f * 1.49, f * 1.49, t + at, 0.14, 0.03, 0.001);
    }
  },
  // The roll-up door: a motor under rattling slats, and the end stop.
  door({ tone, noise }, t) {
    tone('sawtooth', 74, 88, t, 2.2, 0.09, 0.15);
    for (let i = 0; i < 39; i++) noise(t + 0.05 + i * 0.055 + rnd(0, 0.015), 0.03, rnd(0.10, 0.20), 'bandpass', rnd(700, 1700), undefined, 3, 0.002);
    noise(t + 2.2, 0.12, 0.5, 'lowpass', 900, 200);
  },
  chirp({ tone }, t) {
    for (const at of [0, 0.17]) tone('square', 1650, 1900, t + at, 0.07, 0.06, 0.003);
  },
  squeal({ noise, tone }, t) {
    noise(t, 0.9, 0.28, 'bandpass', 1900, 1500, 6, 0.04);
    tone('sawtooth', 820, 690, t, 0.8, 0.05, 0.05);
  },
} satisfies Record<string, (kit: CueKit, t: number) => void>;

export type SceneCue = keyof typeof CUES;
// Set by measuring them against the horn and the engine of the same scenes.
const LEVEL: Partial<Record<SceneCue, number>> = {
  gulls: 1.8, groan: 3, chain: 3, roll: 3, gun: 2, scrape: 2, click: 2, starter: 2.2, rattle: 3, shake: 2.2, ratchet: 1.6, glasses: 2.6, flutter: 2, jingle: 1.5,
  door: 2.8, chirp: 2, squeal: 2.8,
};
const play = (id: SceneCue, to: AudioNode) => playCue((t, kit) => {
  const k = LEVEL[id] ?? 1;
  CUES[id]({
    ...kit,
    tone: (type, f0, f1, at, dur, gain, ...rest) => kit.tone(type, f0, f1, at, dur, gain * k, ...rest),
    noise: (at, dur, gain, ...rest) => kit.noise(at, dur, gain * k, ...rest),
  }, t);
}, to);

/** All that one scene lets out. After cut() it is silent, whatever was still ringing or comes late. */
export function sceneSound() {
  let mix: SceneMix | null = null;
  let over = false;
  const engines: EngineVoice[] = [];
  const out = <T>(make: (m: SceneMix) => T): T | null => {
    if (!over) mix ??= sceneMix();
    return over || !mix ? null : make(mix);
  };
  return {
    cue: (id: SceneCue) => void out((m) => play(id, m.cues)),
    horn: () => void out((m) => playSfx('horn_vapur', 1.2, 1, m.cues)),
    tick: () => void out((m) => playSfx('tick', 0.7, 1, m.cues)),
    say: (clip: AudioBuffer) => void out((m) => playVoiceBuffer(clip, 0, () => {}, 1, m.voice)),
    engine: (snd: EngineSound) => out((m) => {
      const e = startEngineVoice(snd, m.sfx);
      if (e) engines.push(e);
      return e;
    }),
    cut() {
      over = true;
      mix?.cut();
      engines.forEach((e) => e.stop(0.25)); // they would run on unheard
    },
  };
}

// ---------- voice ----------
/** The recordings of these lines, as far as there are any. A line without one is read: no robot voice in here. */
export async function clipsOf(lines: SceneLine[]): Promise<Map<SceneLine, AudioBuffer>> {
  const out = new Map<SceneLine, AudioBuffer>();
  const lang = getLang();
  const manifest = (await fetchVoiceManifest().catch(() => null)) as (Awaited<ReturnType<typeof fetchVoiceManifest>> & { bleep?: BleepList }) | null;
  await Promise.all(lines.map(async (l) => {
    const hash = clipHash(l.who, lang, l.text[lang]);
    if (manifest?.clips[lang]?.[l.who]?.[hash] === undefined) return;
    const file = clipName(hash, lang, l.who, l.text[lang], manifest.bleep, settings.swearFilter);
    const bytes = file && (await clipBytes(audioUrl(`voice/${lang}/${l.who}/${file}.mp3`)));
    const buf = bytes && (await decodeBuffer(bytes));
    if (buf) out.set(l, buf);
  }));
  return out;
}
