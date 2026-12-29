// The very first shift is a player's first look at the real game, so it may bend the rules a little. Every such
// exception belongs here, in one place.

const NEAR_ORDERS = 2; // the third is Nermin's visit (missions/stories.ts), which brings its own pickup
const NEAR_PICKUP = 600; // m of driving

/**
 * The first orders of the first career shift are picked up close by: nobody should drive for minutes before they have
 * something in the car. Returns the longest way to a pickup the board may offer, null for a board with no limit.
 */
export const firstPickupLimit = (shiftIndex: number, ordersStarted: number, daily: boolean): number | null =>
  !daily && shiftIndex === 0 && ordersStarted < NEAR_ORDERS ? NEAR_PICKUP : null;
