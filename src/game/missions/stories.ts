import type { ActiveOrder, DeliveryResult, L10n, OrderOffer, ShiftModifiers } from '../types';
import type { CutsceneDef } from './contract';
import type { BoardCtx } from './director';

// Regulars and specials (stub: filled by the stories step). Offers are built with orders.ts buildMissionOffer and
// carry a `mission` tag; the director puts them on the board in place of a procedural slot.

export function regularOffer(_ctx: BoardCtx): OrderOffer | null {
  return null;
}

export function specialOffer(_ctx: BoardCtx): OrderOffer | null {
  return null;
}

// A regular / special order was delivered (any result: a ruined special retries next shift).
export function onStoryDelivered(_offer: OrderOffer, _result: DeliveryResult): void {}

export function storyAccept(_offer: OrderOffer): CutsceneDef | null {
  return null;
}

export function storyPickup(_order: ActiveOrder): CutsceneDef | null {
  return null;
}

export function storyArrival(_order: ActiveOrder): CutsceneDef | null {
  return null;
}

// End-of-shift teaser for the next regular visit / special.
export function nextHint(): L10n | null {
  return null;
}

// Modifiers for the length of a story order (e.g. lieChanceMul 1.5): numbers multiply, booleans OR.
export function storyMods(_offer: OrderOffer): Partial<ShiftModifiers> {
  return {};
}
