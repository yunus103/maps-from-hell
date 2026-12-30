// A friend's result on the Daily Route, carried by the link they shared: "364-20261230-1240" is the route's number, its
// date and what it paid. Nothing checks it, so it only ever becomes a line of text next to the player's own result. Plain TS.
import { readJSON, writeJSON } from '../storage';
import { dailyDate } from './dailyProgramme';

const KEY = 'mfh.challenge.v1';
const SCORE_MAX = 9999; // ₺, far above what a shift can pay

interface Link { day: number; score: number }
interface Kept extends Link { opened: number } // route of the day the link was opened on
export type Challenge = { kind: 'today'; score: number } | { kind: 'old'; day: number };

const compactDate = (day: number) => dailyDate(day).replaceAll('-', '');
const clamped = (score: number) => Math.min(SCORE_MAX, Math.max(0, Math.round(score)));

export const challengeCode = (day: number, score: number): string => `${day}-${compactDate(day)}-${clamped(score)}`;

/** Null for anything but a route up to today's under its own date. */
export function readChallengeCode(code: string, today: number): Link | null {
  const m = /^(\d{1,5})-(\d{8})-(\d{1,6})$/.exec(code);
  if (!m) return null;
  const day = Number(m[1]);
  return day >= 1 && day <= today && m[2] === compactDate(day) ? { day, score: clamped(Number(m[3])) } : null;
}

/** Kept on the device: a new player has the intro and the tutorial before the title. */
export const keepChallenge = (link: Link, today: number) => writeJSON(KEY, { ...link, opened: today } satisfies Kept);

/** What to say about it today: nothing any more from the day after the link was opened. */
export function challengeOn(today: number): Challenge | null {
  const v = readJSON<Partial<Kept> | null>(KEY, null);
  if (!v || !Number.isInteger(v.day) || !Number.isFinite(v.score)) return null;
  if (v.day === today) return { kind: 'today', score: clamped(v.score!) };
  return v.opened === today ? { kind: 'old', day: v.day! } : null;
}
