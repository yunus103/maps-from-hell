// What waits after this shift: the regular's next visit and the nearest thing money buys. Plain TS.
import { PARTS, PART_MAX, ownsVehicle, partLevels, walletBalance, type PartId } from './economy';
import { nextVisit, type NextVisit } from './missions/stories';
import { VEHICLES, VEHICLE_ORDER, activeVehicle, partPrice, type VehicleDef } from './vehicles';

export type Ahead =
  | { kind: 'visit'; visit: NextVisit }
  | { kind: 'vehicle'; vehicle: VehicleDef; missing: number } // missing: ₺, 0 = the last shift paid for it
  | { kind: 'part'; part: PartId; level: number; missing: number };

type Goal = Exclude<Ahead, { kind: 'visit' }>;

// The cheapest thing not affordable yet, unless `earned` (what the shift put into the wallet) just reached one.
function nextGoal(earned: number): Goal | null {
  const wallet = walletBalance();
  const active = activeVehicle();
  const levels = partLevels(active.id);
  const goals: { price: number; goal: Goal }[] = [];
  const add = (price: number, goal: Goal) => goals.push({ price, goal: { ...goal, missing: Math.max(0, price - wallet) } });
  for (const id of VEHICLE_ORDER) if (!ownsVehicle(id)) add(VEHICLES[id].price, { kind: 'vehicle', vehicle: VEHICLES[id], missing: 0 });
  for (const part of PARTS) if (levels[part] < PART_MAX) add(partPrice(active, levels[part] + 1), { kind: 'part', part, level: levels[part] + 1, missing: 0 });
  goals.sort((a, b) => a.price - b.price);
  const reached = goals.filter((g) => g.price <= wallet && g.price > wallet - earned).pop();
  return (reached ?? goals.find((g) => g.price > wallet))?.goal ?? null;
}

export function ahead(earned: number): Ahead[] {
  const out: Ahead[] = [];
  const visit = nextVisit();
  if (visit) out.push({ kind: 'visit', visit });
  const goal = nextGoal(earned);
  if (goal) out.push(goal);
  return out;
}
