// Decides which drained pedestrian bark or traffic driver's shout is actually spoken (logic only; npcVoice.ts
// plays it). One line at a time, spaced out, nearest-and-most-important first. Barks that lose are dropped, not queued.
import type { Archetype, BarkTopic } from '../world/pedCast';
import { driverLines, driverSpeaker, npcLines, NPC_SPEAKER } from './npcLines';
import type { CityBark, DriverYell, L10n } from './types';

export const HEAR_RANGE = 40; // m from the car
export const GAP = 2.5; // s of silence between two lines
export const PASS_GAP = 20; // s between two 'pass' lines
export const DRIVER_GAP = 6; // s between two drivers' lines: a pile-up shouts once
export const HOLD = 0.8; // s the best blocked bark waits for the slot (YOLDAŞ talking, line playing, gap)
const DRIVER_HOLD = 2.5; // s for a driver's shout: YOLDAŞ often reacts to the same crash first
export const RECENT = 6; // per archetype (drivers share one): lines not repeated within this many picks
const READ_CHARS_PER_S = 15;

const PRIORITY: Record<BarkTopic, number> = { hit: 7, stopTraffic: 6, near: 5, horn: 4, gather: 3, argue: 2, pass: 1 };

type Who = Archetype | 'driver';

export interface NpcPick {
  text: L10n;
  speaker: string;
  arch: Who;
  topic: BarkTopic;
  x: number;
  z: number;
}

// How long an unvoiced line "occupies" the speaking slot.
export const estimateSeconds = (text: string) => Math.max(1, text.length / READ_CHARS_PER_S + 0.3);

type Cand = { topic: BarkTopic; arch: Who; speaker: string; x: number; z: number };

const linesOf = (arch: Who, topic: BarkTopic): readonly L10n[] =>
  arch === 'driver' ? (topic === 'hit' || topic === 'near' ? driverLines(topic) : []) : npcLines(arch, topic);

export interface NpcBarkPicker {
  // now: seconds on any monotonic clock. busy: a previous line is still playing (npcVoice.isBusy).
  // drivers: traffic drivers' shouts since the last call.
  pick(
    now: number, barks: readonly CityBark[], carX: number, carZ: number, yoldasSpeaking: boolean, busy: boolean,
    drivers?: readonly DriverYell[],
  ): NpcPick | null;
}

export function createNpcBarkPicker(rand: () => number = Math.random): NpcBarkPicker {
  let lastQuiet = -Infinity; // last time the slot was seen busy or a line was handed out
  let lastPass = -Infinity;
  let lastDriver = -Infinity;
  let held: (Cand & { until: number }) | null = null;
  const recent = new Map<Who, string[]>();

  const dist = (c: Cand, x: number, z: number) => Math.hypot(c.x - x, c.z - z);
  const better = (a: Cand, b: Cand, x: number, z: number) =>
    PRIORITY[a.topic] !== PRIORITY[b.topic] ? PRIORITY[a.topic] > PRIORITY[b.topic] : dist(a, x, z) < dist(b, x, z);

  function line(arch: Who, topic: BarkTopic): L10n | null {
    const pool = linesOf(arch, topic);
    if (!pool.length) return null;
    const mem = recent.get(arch) ?? [];
    let choices: readonly L10n[] = pool.filter((l) => !mem.includes(l.tr));
    if (!choices.length) choices = pool.length > 1 ? pool.filter((l) => l.tr !== mem[mem.length - 1]) : pool;
    const l = choices[Math.min(choices.length - 1, Math.floor(rand() * choices.length))];
    mem.push(l.tr);
    if (mem.length > RECENT) mem.shift();
    recent.set(arch, mem);
    return l;
  }

  return {
    pick(now, barks, carX, carZ, yoldasSpeaking, busy, drivers = []) {
      if (busy) lastQuiet = now;
      const prev = held && now <= held.until ? held : null;
      let best: Cand | null = prev;
      held = null;
      const heard = (c: Cand) => dist(c, carX, carZ) <= HEAR_RANGE && linesOf(c.arch, c.topic).length > 0;
      for (const b of barks) {
        if (!b.topic || b.kid) continue;
        const arch = b.arch as Archetype;
        const c: Cand = { topic: b.topic, arch, speaker: NPC_SPEAKER[arch], x: b.x, z: b.z };
        if (heard(c) && (!best || better(c, best, carX, carZ))) best = c;
      }
      if (now - lastDriver >= DRIVER_GAP)
        for (const y of drivers) {
          const c: Cand = { topic: y.topic, arch: 'driver', speaker: driverSpeaker(y.vehicle, y.seed), x: y.x, z: y.z };
          if (heard(c) && (!best || better(c, best, carX, carZ))) best = c;
        }
      if (best && (dist(best, carX, carZ) > HEAR_RANGE || (best.topic === 'pass' && now - lastPass < PASS_GAP))) best = null;
      if (!best) return null;
      if (yoldasSpeaking || busy || now - lastQuiet < GAP) {
        held = { ...best, until: best === prev && prev ? prev.until : now + (best.arch === 'driver' ? DRIVER_HOLD : HOLD) };
        return null;
      }
      const text = line(best.arch, best.topic);
      if (!text) return null;
      lastQuiet = now;
      if (best.topic === 'pass') lastPass = now;
      if (best.arch === 'driver') lastDriver = now;
      return { text, speaker: best.speaker, arch: best.arch, topic: best.topic, x: best.x, z: best.z };
    },
  };
}
