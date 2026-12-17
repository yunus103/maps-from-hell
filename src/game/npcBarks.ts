// Decides which drained pedestrian bark or traffic driver's shout is actually spoken (logic only; npcVoice.ts
// plays it). One NPC line at a time and a playing line is never cut: the best candidate waits for the slot for a
// short while (its topic's HOLD), then it is out of date and dropped. NPC lines do not wait for YOLDAŞ: they come
// from the street and play over her (npcVoice ducks her a little).
import type { Archetype, BarkTopic } from '../world/pedCast';
import { DRIVER_SHORT_SHARE, driverLines, driverShortLines, driverSpeaker, KADIN_SPEAKER, kadinLines, npcLines, NPC_SPEAKER } from './npcLines';
import type { CityBark, DriverYell, L10n } from './types';

export const HEAR_RANGE = 45; // m from the car
export const GAP = 0.6; // s of silence between two NPC lines
export const PASS_GAP = 20; // s between two 'pass' lines
export const NEAR_GAP = 3; // s between two pedestrians' close-pass lines
export const DRIVER_NEAR_GAP = 8; // s between two drivers' close-call / cut-off shouts
export const KADIN_GAP = 90; // s between two kadın sürücü shouts: it stays a surprise
export const RECENT = 6; // per archetype (drivers share one): lines not repeated within this many picks
const READ_CHARS_PER_S = 15;

// 'kadin' is the shout at the kadın sürücü car; the rest are pedestrian topics (drivers use hit / near).
export type NpcTopic = BarkTopic | 'kadin';
const PRIORITY: Record<NpcTopic, number> = { hit: 8, kadin: 7, near: 5, stopTraffic: 4, horn: 4, gather: 2, argue: 2, pass: 1 };
// s a candidate may wait for the slot (a line playing, the gap) before it is out of date
const HOLD: Record<NpcTopic, number> = { hit: 3, kadin: 3, near: 1.2, stopTraffic: 0.6, horn: 0.6, gather: 0.6, argue: 0.6, pass: 0.6 };

type Who = Archetype | 'driver' | 'kadin';

export interface NpcPick {
  text: L10n;
  speaker: string;
  arch: Who;
  topic: NpcTopic;
  x: number;
  z: number;
  since: number; // when the bark / shout came in (the latency clock starts here)
}

export type DropReason = 'outranked' | 'stale' | 'spacing' | 'range' | 'noLines';
export interface PickerStats {
  candidates: number; // voiced barks and shouts that came in within range
  picked: number;
  dropped: Record<DropReason, number>;
}

// How long an unvoiced line "occupies" the speaking slot.
export const estimateSeconds = (text: string) => Math.max(1, text.length / READ_CHARS_PER_S + 0.3);

type Cand = { topic: NpcTopic; arch: Who; speaker: string; x: number; z: number; since: number; until: number };

function pool(arch: Who, topic: NpcTopic, short: boolean): readonly L10n[] {
  if (arch === 'kadin') return kadinLines();
  if (arch === 'driver') return short ? driverShortLines() : topic === 'hit' || topic === 'near' ? driverLines(topic) : [];
  return topic === 'kadin' ? [] : npcLines(arch, topic);
}

export interface NpcBarkPicker {
  // now: seconds on any monotonic clock. busy: an NPC line is still playing (npcVoice). held: a cutscene owns the
  // voice: nothing is said and nothing waits. drivers: traffic drivers' shouts since the last call. ready(speaker,
  // text): that line's clip can start right now (decoded); ready lines are preferred among the fresh ones.
  pick(
    now: number, barks: readonly CityBark[], carX: number, carZ: number, held: boolean, busy: boolean,
    drivers?: readonly DriverYell[], ready?: (speaker: string, text: L10n) => boolean,
  ): NpcPick | null;
  stats: PickerStats;
}

export function createNpcBarkPicker(rand: () => number = Math.random): NpcBarkPicker {
  let lastEnd = -Infinity; // last time the slot was seen busy or a line was handed out
  let lastPass = -Infinity;
  let lastNear = -Infinity;
  let lastDriverNear = -Infinity;
  let lastKadin = -Infinity;
  let held: Cand | null = null;
  const recent = new Map<Who, string[]>();
  const stats: PickerStats = { candidates: 0, picked: 0, dropped: { outranked: 0, stale: 0, spacing: 0, range: 0, noLines: 0 } };

  const dist = (c: { x: number; z: number }, x: number, z: number) => Math.hypot(c.x - x, c.z - z);
  // Higher priority first; same priority: the newer event (it is what the player just did), then the nearer.
  const better = (a: Cand, b: Cand, x: number, z: number) =>
    PRIORITY[a.topic] !== PRIORITY[b.topic] ? PRIORITY[a.topic] > PRIORITY[b.topic]
    : a.since !== b.since ? a.since > b.since : dist(a, x, z) < dist(b, x, z);

  // Topic spacing: a candidate the spacing rules forbid right now is dropped on arrival.
  function spaced(c: Cand, now: number) {
    if (c.topic === 'pass') return now - lastPass >= PASS_GAP;
    if (c.topic === 'kadin') return now - lastKadin >= KADIN_GAP;
    if (c.topic === 'near') return now - (c.arch === 'driver' ? lastDriverNear : lastNear) >= (c.arch === 'driver' ? DRIVER_NEAR_GAP : NEAR_GAP);
    return true;
  }

  function line(c: Cand, ready?: (speaker: string, text: L10n) => boolean): L10n | null {
    const lines = pool(c.arch, c.topic, c.arch === 'driver' && rand() < DRIVER_SHORT_SHARE);
    if (!lines.length) return null;
    const mem = recent.get(c.arch) ?? [];
    let choices: readonly L10n[] = lines.filter((l) => !mem.includes(l.tr));
    if (!choices.length) choices = lines.length > 1 ? lines.filter((l) => l.tr !== mem[mem.length - 1]) : lines;
    const warm = ready ? choices.filter((l) => ready(c.speaker, l)) : [];
    if (warm.length) choices = warm;
    const l = choices[Math.min(choices.length - 1, Math.floor(rand() * choices.length))];
    mem.push(l.tr);
    if (mem.length > RECENT) mem.shift();
    recent.set(c.arch, mem);
    return l;
  }

  return {
    stats,
    pick(now, barks, carX, carZ, isHeld, busy, drivers = [], ready) {
      if (busy) lastEnd = now;
      let best: Cand | null = held && now <= held.until ? held : null;
      if (held && !best) stats.dropped.stale++;
      held = null;
      const offer = (c: Cand) => {
        if (pool(c.arch, c.topic, false).length === 0) return void stats.dropped.noLines++;
        if (dist(c, carX, carZ) > HEAR_RANGE) return void stats.dropped.range++;
        stats.candidates++;
        if (!spaced(c, now)) return void stats.dropped.spacing++;
        if (!best) best = c;
        else if (better(c, best, carX, carZ)) {
          stats.dropped.outranked++;
          best = c;
        } else stats.dropped.outranked++;
      };
      for (const b of barks) {
        if (!b.topic || b.kid) continue;
        const arch = b.arch as Archetype;
        offer({ topic: b.topic, arch, speaker: NPC_SPEAKER[arch], x: b.x, z: b.z, since: now, until: now + HOLD[b.topic] });
      }
      for (const y of drivers) {
        if (y.female && now - lastKadin >= KADIN_GAP) {
          offer({ topic: 'kadin', arch: 'kadin', speaker: KADIN_SPEAKER, x: y.x, z: y.z, since: now, until: now + HOLD.kadin });
          continue;
        }
        offer({ topic: y.topic, arch: 'driver', speaker: driverSpeaker(y.vehicle, y.seed, y.female), x: y.x, z: y.z, since: now, until: now + HOLD[y.topic] });
      }
      const c: Cand | null = best;
      if (!c) return null;
      if (isHeld) {
        stats.dropped.stale++;
        return null;
      }
      if (busy || now - lastEnd < GAP) {
        held = c;
        return null;
      }
      const text = line(c, ready);
      if (!text) return null;
      lastEnd = now;
      if (c.topic === 'pass') lastPass = now;
      if (c.topic === 'kadin') lastKadin = now;
      if (c.topic === 'near') {
        if (c.arch === 'driver') lastDriverNear = now;
        else lastNear = now;
      }
      stats.picked++;
      return { text, speaker: c.speaker, arch: c.arch, topic: c.topic, x: c.x, z: c.z, since: c.since };
    },
  };
}
