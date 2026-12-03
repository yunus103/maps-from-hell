// Scripted voice timelines: prints what YOLDAŞ (and friends) say when, for the speaking-slot rules in voice.ts.
// No audio: lines run as subtitles for their reading time, like before the first gesture.
// node -e "import('vite').then(async({createServer})=>{const s=await createServer({server:{middlewareMode:true,hmr:false},appType:'custom',logLevel:'error'});await (await s.ssrLoadModule('/tools/voiceSim.ts')).run();await s.close()})"
import type { Speaker, Voice } from '../src/game/types';

const DT = 1 / 30;
const TEYZE: Speaker = { kind: 'passenger', label: { en: 'Teyze', tr: 'Teyze' }, pitch: 1, rate: 1 };

type Step = [at: number, act: (v: Voice) => void];

export async function run() {
  // Browser globals voice.ts and lang.ts touch; no manifest and no speechSynthesis, so every line is a subtitle.
  const g = globalThis as Record<string, unknown>;
  g.addEventListener = () => {};
  g.window = { addEventListener() {}, removeEventListener() {} };
  g.document = { addEventListener() {}, hidden: false };
  g.localStorage = { getItem: () => 'tr', setItem() {} };
  g.fetch = () => Promise.reject(new Error('offline'));
  console.info = () => {};
  const { createVoice } = await import('../src/game/voice');

  function sim(name: string, until: number, steps: Step[]) {
    const v = createVoice();
    const out: string[] = [];
    let shown: unknown = null;
    let i = 0;
    for (let t = 0; t <= until; t += DT) {
      while (i < steps.length && steps[i][0] <= t + 1e-6) steps[i++][1](v);
      v.update(DT);
      const sub = v.current();
      if (sub && sub !== shown) out.push(`${t.toFixed(1)} "${sub.text.length > 34 ? sub.text.slice(0, 33) + '…' : sub.text}"`);
      else if (!sub && shown) out.push(`${t.toFixed(1)} (quiet)`);
      shown = sub;
    }
    console.log(`${name}: ${out.join(' | ') || '(silence)'}`);
  }

  // Navigator stand-in: a command is valid while it is the current one.
  let cmd = 0;
  const nav = (v: Voice, line: 'dir_right' | 'dir_arrive_right' | 'pre_right' | 'dir_left', params?: Record<string, number>) => {
    const id = ++cmd;
    v.say(line, { priority: 'nav', params, valid: () => cmd === id });
  };

  sim('nav cuts a long reaction', 6, [
    [0, (v) => v.say('re_chain')],
    [2, (v) => nav(v, 'dir_right')],
  ]);
  sim('nav cuts a long reaction, junction 2.5 s away', 6, [
    [0, (v) => v.say('re_chain')],
    [2, (v) => {
      v.turnAhead(2.5);
      nav(v, 'dir_right');
    }],
  ]);
  sim('nav at the very start of a reaction', 5, [
    [0, (v) => v.say('re_chain')],
    [0.2, (v) => nav(v, 'dir_right')],
  ]);
  sim('delivery with nav pending', 12, [
    [0, (v) => v.say('re_combo')],
    [0.5, (v) => nav(v, 'dir_arrive_right')],
    [1.5, (v) => {
      cmd++; // delivered: the navigator drops its command
      v.say('re_five_star');
    }],
    [1.6, (v) => v.say('shift_update')],
  ]);
  sim('crash burst (3 crashes + a fake road in 2.5 s)', 8, [
    [0, (v) => v.say('re_crash_1', { ttl: 4 })],
    [1, (v) => v.say('re_crash_2', { ttl: 4 })],
    [1.5, (v) => v.say('fk_mural_own')],
    [2.5, (v) => v.say('re_crash_3', { ttl: 4 })],
  ]);
  sim('crash pile-up (5 crashes in 2 s)', 8, [
    [0, (v) => v.say('re_crash_1', { ttl: 4 })],
    [0.5, (v) => v.say('re_crash_1', { ttl: 4 })],
    [1, (v) => v.say('re_crash_2', { ttl: 4 })],
    [1.5, (v) => v.say('re_crash_2', { ttl: 4 })],
    [2, (v) => v.say('re_crash_3', { ttl: 4 })],
  ]);
  sim('stale nav, nothing waiting (junction passed at 0.5 s)', 4, [
    [0, (v) => nav(v, 'pre_right', { d: 137.2 })],
    [0.5, () => cmd++],
  ]);
  sim('chatter with a turn 5 s ahead, then calm', 12, [
    [0, (v) => v.turnAhead(5)],
    [0.5, (v) => v.sayText({ en: 'Have you eaten?', tr: 'Bir şey yedin mi yavrum?' }, { speaker: TEYZE, priority: 'chatter' })],
    [4, (v) => v.turnAhead(20)],
    [6, (v) => v.sayText({ en: 'My grandson drives too.', tr: 'Torunum da şoför.' }, { speaker: TEYZE, priority: 'chatter' })],
  ]);
  sim('order cancel mid-instruction', 6, [
    [0, (v) => nav(v, 'pre_right', { d: 37.2 })],
    [0.8, (v) => {
      v.flush();
      cmd++;
      v.say('re_cancel');
    }],
  ]);
  sim('talk cap: a reaction every 2 s', 24, [
    [0, (v) => v.say('re_ignore_1')],
    [2, (v) => v.say('re_dodged')],
    [4, (v) => v.say('re_late')],
    [6, (v) => v.say('re_detour_skip')],
    [8, (v) => v.say('re_ignore_2')],
    [10, (v) => v.say('re_mem_wrong')],
    [12, (v) => v.say('re_recalc')],
    [14, (v) => v.say('re_insured')],
  ]);
}
