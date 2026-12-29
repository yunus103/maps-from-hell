import type { L10n, LineId, NavEvent, NavView, ShiftState, Voice, YoldasMood } from './types';
import { getLang } from './lang';
import { LINES } from './lines';
import { maskSwears } from './swears';

// Breaks dead air. A plain "go straight" is not spoken, and chatter waits for 8 s without a junction, which a city
// street hardly ever has: whoever drives well can go a minute without a word. After a silence this says a line that
// needs no occasion, if it ends before the next junction call. Only recorded lines, and none heard earlier this shift.

const SILENCE = 15; // s of driving without a voice, a crash or a scene
const RETRY = 2; // s until the next try when the speaking slot did not take it
const SLOT_WAIT = 0.8; // s the line may wait for the slot
const MARGIN = 0.4; // s between its last word and the next call
const STRAIGHT_ROOM = 1.2; // s past a junction that needs no call: voice.ts lets a line that is nearly over finish
const MIN_SPEED = 2; // m/s: standing still is a rest, not dead air
const READ_RATE = 14; // characters per second of a line without a clip (English)

// All variants of a line, or those whose Turkish starts with one of `starts`.
const of = (id: LineId, ...starts: string[]): L10n[] =>
  [LINES[id].text, ...(LINES[id].variants ?? [])].filter((l) => !starts.length || starts.some((s) => l.tr.startsWith(s)));

const ANY_MOOD = [
  ...of('battery_low', 'Kapanırsam', 'Gir bi kafeye'), ...of('re_crash_2', 'Harita verimiz'), ...of('prk_weaver'), ...of('prk_local'),
];
const CALM = [
  ...of('scenic_view', 'Bi camdan', 'Şurda durup', 'Çek bi'), ...of('shift_start', 'Yine biz'), ...of('mood_down_0', 'Böyle böyle'),
  ...of('ad_premium'), ...of('prk_buddy'), ...of('prk_sweet'), ...of('fol_0'),
];
const CROSS = [
  ...of('morning_trouble'), ...of('xs_angry', 'Bugün sakin'), ...of('re_crash_sorry', 'Of.', 'Yeter ki'), ...of('prk_credit'),
  ...of('fol_1', 'Hı. Böyle', 'Tamam. Belki'),
];
const SEEN_THROUGH = [...of('xs_hunter'), ...of('prk_ezber')];
const SEEN_THROUGH_AT = 2; // lies caught this shift

export const smallTalkLines = (mood: YoldasMood, caught: number): L10n[] =>
  [...ANY_MOOD, ...(mood === 0 ? CALM : CROSS), ...(caught >= SEEN_THROUGH_AT ? SEEN_THROUGH : [])];

// Seconds until she may have to speak again. A plain straight has no call of its own; what comes after it is unknown.
function room(nav: NavView, speed: number, callDistance: number): number {
  if (nav.distance === null || nav.icon === 'recalc' || nav.icon === 'none') return 0;
  return nav.icon === 'straight' ? nav.distance / speed + STRAIGHT_ROOM : (nav.distance - callDistance) / speed;
}

export interface SmallTalkNow {
  nav: NavView;
  speed: number; // m/s
  loud: boolean; // someone in the street is talking, or a crash
  hush: boolean; // a sleeping passenger
}

// clip: seconds of a line's recording, null without one.
export function createSmallTalk(voice: Voice, clip: (l: L10n) => number | null, rand: () => number = Math.random) {
  let quiet = 0;
  let caught = 0;
  let count = 0;
  let clock = 0;
  const heard = new Set<string>(); // this shift
  const said = new Map<string, number>(); // since the page loaded: the ones not said yet go first, then the oldest
  const wasHeard = (l: L10n) => [l.tr, l.en].some((t) => heard.has(t) || heard.has(maskSwears(t)));
  const seconds = (l: L10n) => clip(l) ?? (getLang() === 'tr' ? Infinity : l.en.length / READ_RATE);

  return {
    onNavEvent(e: NavEvent) {
      if (e.type === 'decision' && e.outcome === 'dodgeLie') caught++;
    },
    update(dt: number, s: ShiftState, now: SmallTalkNow) {
      if (s.clock01 < clock) { // a new shift
        heard.clear();
        caught = 0;
      }
      clock = s.clock01;
      const line = voice.current();
      if (line) heard.add(line.text);
      if (line || now.loud || s.phase !== 'driving' || s.cutscene) quiet = 0;
      else if (now.speed > MIN_SPEED) quiet += dt;
      if (quiet < SILENCE || now.hush || now.speed <= MIN_SPEED || s.mods.silent || s.mods.phoneDead) return;
      const free = room(now.nav, now.speed, s.mods.callDistance) - MARGIN;
      if (free <= 0) return;
      const lines = smallTalkLines(now.nav.mood, caught).filter((l) => !wasHeard(l) && seconds(l) <= free);
      if (!lines.length) return;
      quiet = SILENCE - RETRY;
      const fresh = lines.filter((l) => !said.has(l.tr));
      const pick = fresh.length ? fresh[Math.floor(rand() * fresh.length)] : lines.sort((a, b) => said.get(a.tr)! - said.get(b.tr)!)[0];
      voice.sayText(pick, { ttl: SLOT_WAIT, onPlay: () => said.set(pick.tr, ++count) });
    },
  };
}
