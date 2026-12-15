import type { OrderOffer } from '../types';
import type { JobRule, LockedCard } from './contract';
import type { BoardCtx } from './director';

// Vehicle and cargo jobs (stub: filled by the vehicle-jobs step).

// One of the active vehicle's jobs for a board slot, or null.
export function vehicleJobOffer(_ctx: BoardCtx): OrderOffer | null {
  return null;
}

// The board's greyed teaser for a job the active vehicle cannot take, or null.
export function lockedCard(_ctx: BoardCtx): LockedCard | null {
  return null;
}

export function jobRule(_offer: OrderOffer): JobRule {
  return { kind: 'plain' };
}
