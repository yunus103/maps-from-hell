// Side systems that follow a shift without steering it: they hear every event, are saved with an unfinished shift and
// may pay a bonus. A new one gets its own file and one line in createWatchers; shift.ts does not change for it. Plain TS.
import { createEncounters } from './encounters';
import type { DoorMoment } from './missions/contract';
import { createRematch } from './rematch';
import type { CarSample, DeliveryResult, L10n, NavEvent, RoadGraph, ShiftEvent, ShiftState, ShiftSummary, Voice } from './types';
import { createFunnel } from './funnel';
import { createGoals } from './goalWatch';
import { rewardWatcher } from './rewards';

export interface WatchHost {
  graph: RoadGraph;
  state: Readonly<ShiftState>;
  voice: Voice;
  rand: () => number; // the shift's own stream: the same for everyone on a Daily Route
  emit(e: ShiftEvent): void;
  pay(amount: number): void; // ₺ earned on top of the orders (ShiftSummary.bonusCash); the watcher says why
}

export interface ShiftWatcher {
  readonly id: string; // its key in the saved shift
  start?(): void; // a run begins: week, daily, vehicle, updates and cards are set. Not called for one taken up again
  nav?(e: NavEvent): void; // before the shift handles it
  event?(e: ShiftEvent): void; // must not emit the kind of event it reacts to
  door?(moment: Readonly<DoorMoment>, result: DeliveryResult): L10n | null; // other words for the customer at the door
  tick?(dt: number, car: CarSample): void; // every frame on the road, cutscenes and pauses excluded
  finish?(sum: ShiftSummary): void; // the shift is over and banked: add your own optional fields
  reset(): void;
  save?(): unknown; // JSON only; a Place is stored by id
  load?(saved: unknown): void; // after reset(); from an older build it may be undefined or of another shape
}

export function createWatchers(host: WatchHost): ShiftWatcher[] {
  return [createFunnel(host), createRematch(host), createEncounters(host), createGoals(host), rewardWatcher()];
}
