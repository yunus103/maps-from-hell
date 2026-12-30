// What the career's last jobs were: kind, item, customer, shop, door and streets, so that the next boards bring something
// else. Only career shifts write or read it; the Daily Route is the same for everyone and never comes here. Plain TS.
import type { EdgeId, NodeId, OrderOffer, Place, RoadGraph } from './types';
import { readJSON, writeJSON } from '../storage';
import { districtAt } from '../world/districtMap';

const KEY = 'mfh.jobs.v1';
const KEPT = 40; // jobs, some eight shifts
const STREETS_FOR = 15; // jobs whose streets count as just driven
const STARTS_KEPT = 6;
const FLOOR = 0.04; // weight of what was used by the last job

interface Job {
  f: string; // familyOf
  i: string; // item id
  c?: string; // customer (English name)
  p: number; // pickup place id
  d: number; // door place id
  a?: string; // the door's district
  r: number[]; // streets of the honest way, streetKey
}
/** The boards' short memory (orders.ts): what was shown lately, taken or not. */
export interface BoardMemory { items: string[]; shops: number[]; names: string[]; notes: string[] }
interface Start { shift: number; id: string } // startSpots.ts; shift: careerShifts() it was for
interface Save { jobs: Job[]; shown: BoardMemory; starts: Start[] }

const list = <T>(v: unknown, ok: (x: unknown) => x is T): T[] => (Array.isArray(v) ? v.filter(ok) : []);
const isText = (v: unknown): v is string => typeof v === 'string';
const isNumber = (v: unknown): v is number => Number.isFinite(v);
const isJob = (v: unknown): v is Job => {
  const j = v as Partial<Job> | null;
  return !!j && typeof j === 'object' && isText(j.f) && isText(j.i) && isNumber(j.p) && isNumber(j.d) && Array.isArray(j.r) && j.r.every(isNumber);
};

const isStart = (v: unknown): v is Start => !!v && typeof v === 'object' && isNumber((v as Start).shift) && isText((v as Start).id);

function read(): Save {
  const v = readJSON<Partial<Save> | null>(KEY, null);
  const s = v?.shown;
  return {
    jobs: list(v?.jobs, isJob).slice(-KEPT), starts: list(v?.starts, isStart).slice(-STARTS_KEPT),
    shown: { items: list(s?.items, isText), shops: list(s?.shops, isNumber), names: list(s?.names, isText), notes: list(s?.notes, isText) },
  };
}
const save = read();
let streetAge = new Map<number, number>(); // streetKey -> jobs since
function indexStreets() {
  streetAge = new Map();
  save.jobs.slice(-STREETS_FOR).forEach((j, i, l) => j.r.forEach((s) => streetAge.set(s, l.length - 1 - i)));
}
indexStreets();

export const streetKey = (graph: RoadGraph, edge: EdgeId, toward: NodeId): number => edge * 2 + (graph.edges[edge].b === toward ? 1 : 0);

/** The kind of job as a player would name it: the same one again is what feels repeated. */
export function familyOf(o: OrderOffer): string {
  const m = o.mission;
  if (!m) return o.item.passenger ? `ride:${o.item.passenger}` : 'plain';
  return m.kind === 'vehicle' || m.kind === 'big' ? `${m.kind}:${m.job}` : m.kind === 'regular' ? `regular:${m.regular}` : `special:${m.special}`;
}

export function noteJob(o: OrderOffer, streets: number[], shown: BoardMemory) {
  const district = districtAt(o.dropoff.x, o.dropoff.z);
  save.jobs.push({
    f: familyOf(o), i: o.item.id, p: o.pickup.id, d: o.dropoff.id, r: [...new Set(streets)],
    ...(o.customer ? { c: o.customer.en } : {}), ...(district ? { a: district } : {}),
  });
  save.jobs = save.jobs.slice(-KEPT);
  save.shown = shown;
  indexStreets();
  writeJSON(KEY, save);
}
export const shownLately = (): BoardMemory => save.shown;

export function noteStart(shift: number, id: string) {
  save.starts = [...save.starts, { shift, id }].slice(-STARTS_KEPT);
  writeJSON(KEY, save);
}
export const lastStarts = (): readonly Start[] => save.starts;

/** Jobs taken since the last one that fits: 0 = the last one, Infinity = none that is remembered. */
function since(fits: (j: Job) => boolean): number {
  for (let n = 0; n < save.jobs.length; n++) if (fits(save.jobs[save.jobs.length - 1 - n])) return n;
  return Infinity;
}
export const sinceFamily = (family: string): number => since((j) => j.f === family);

// 1 for what has not come up for `span` jobs, falling to FLOOR for the last one.
const rested = (age: number, span: number): number => Math.max(FLOOR, Math.min(1, ((age + 1) / span) ** 2));
export const itemWeight = (id: string): number => rested(since((j) => j.i === id), 24);
export const customerWeight = (name: string): number => rested(since((j) => j.c === name), 30);
export const placeWeight = (p: Place): number => rested(since((j) => j.d === p.id || j.p === p.id), p.kind === 'home' ? 20 : 14);

/** Doors in a row in this district, up to the last job. */
export function stay(district: string): number {
  const n = since((j) => j.a !== district);
  return n === Infinity ? save.jobs.length : n;
}

/** How well a way is known: share of its length driven by one of the last jobs, a street counting less the longer ago. */
export function knownShare(graph: RoadGraph, streets: number[]): number {
  let all = 0;
  let known = 0;
  for (const s of new Set(streets)) {
    const { length } = graph.edges[s >> 1];
    all += length;
    const age = streetAge.get(s);
    if (age !== undefined) known += length * (1 - age / STREETS_FOR);
  }
  return all > 0 ? known / all : 0;
}

/** One draw from `from`, the heavier the likelier. */
export function pickWeighted<T>(from: T[], weight: (v: T) => number, rand: () => number): T {
  const w = from.map(weight);
  let at = rand() * w.reduce((s, v) => s + v, 0);
  for (let i = 0; i < from.length; i++) if ((at -= w[i]) < 0) return from[i];
  return from[from.length - 1];
}
export const pickRested = (from: Place[], rand: () => number): Place => pickWeighted(from, placeWeight, rand);
