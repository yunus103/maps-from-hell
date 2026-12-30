// Persistent garage save: the wallet, owned vehicles and cosmetics, and what is equipped. Storage only; prices and
// rules live in vehicles.ts and cosmetics.ts.

import { readJSON, writeJSON } from '../storage';
import { vehicleBought } from './telemetry';

const KEY = 'mfh.garage.v1';

export type Slot = 'paint' | 'rim' | 'mirror' | 'sticker' | 'roof' | 'horn' | 'face';
export type PartId = 'engine' | 'tyres' | 'body';
export type PartLevels = Record<PartId, number>; // 0 = stock
export const PARTS: PartId[] = ['engine', 'tyres', 'body'];
export const PART_MAX = 3;

interface Save {
  wallet: number;
  vehicles: string[]; // owned, besides the starter
  vehicle: string; // active
  cosmetics: string[]; // owned
  equipped: Partial<Record<Slot, string>>;
  parts: Record<string, Partial<PartLevels>>; // by vehicle
}

function read(): Save {
  const fresh: Save = { wallet: 0, vehicles: [], vehicle: 'sedan', cosmetics: [], equipped: {}, parts: {} };
  const v = readJSON<Partial<Save> | null>(KEY, null);
  if (v && typeof v.wallet === 'number') {
    const s = { ...fresh, ...v, wallet: Math.max(0, Math.round(v.wallet)) };
    // A damaged field must not stop the boot.
    if (!Array.isArray(s.vehicles)) s.vehicles = [];
    if (!Array.isArray(s.cosmetics)) s.cosmetics = [];
    if (typeof s.vehicle !== 'string') s.vehicle = 'sedan';
    if (!s.equipped || typeof s.equipped !== 'object') s.equipped = {};
    // The pat-pat was replaced by the taxi.
    s.vehicles = [...new Set(s.vehicles.map((id) => (id === 'patpat' ? 'taxi' : id)))];
    if (s.vehicle === 'patpat') s.vehicle = 'taxi';
    if (!s.parts || typeof s.parts !== 'object') s.parts = {};
    return s;
  }
  return fresh;
}

const save = read();
const listeners = new Set<() => void>();

const tell = () => {
  for (const f of listeners) f();
};
function commit() {
  writeJSON(KEY, save);
  tell();
}

export const onEconomyChange = (f: () => void) => void listeners.add(f);
export const walletBalance = (): number => save.wallet;

// End of shift: the net goes into the wallet. A loss deeper than the wallet is waived (the free basic repair),
// so the player can never be locked out of a new shift.
export function bank(net: number): { wallet: number; forgiven: number } {
  const after = save.wallet + Math.round(net);
  save.wallet = Math.max(0, after);
  commit();
  return { wallet: save.wallet, forgiven: Math.max(0, -after) };
}

export function spend(amount: number): boolean {
  if (amount <= 0 || amount > save.wallet) return false;
  save.wallet -= amount;
  commit();
  return true;
}

export const ownsVehicle = (id: string): boolean => id === 'sedan' || save.vehicles.includes(id);
export const activeVehicleId = (): string => loan ?? save.vehicle;

// ---------- a vehicle on loan ----------
// Until endLoan() the active vehicle is the loaned one, owned or not, with stock parts: car, sound, pay and orders all
// follow. It is never saved: the player's own choice, vehicles and parts stay as they are however the drive ends. The shift
// puts it into its own snapshot (resumed, it is on loan again) and gives it back at the shift's end and on the title.
//   Daily Route: shift.ts does it all. One career shift: loanVehicle(id) on the title, then start the shift as usual.
let loan: string | null = null;
export const loanedVehicle = (): string | null => loan;
export function loanVehicle(id: string | null) {
  if (loan === id) return;
  loan = id;
  tell();
}
export const endLoan = () => loanVehicle(null);

export function buyVehicle(id: string, price: number): boolean {
  if (ownsVehicle(id) || !spend(price)) return false;
  save.vehicles.push(id);
  save.vehicle = id;
  commit();
  vehicleBought(id, price);
  return true;
}

export function partLevels(vehicle: string): PartLevels {
  const own = save.parts[vehicle] ?? {};
  const level = (p: PartId) => Math.min(PART_MAX, Math.max(0, Math.floor(Number(own[p]) || 0)));
  return { engine: level('engine'), tyres: level('tyres'), body: level('body') };
}

const STOCK: PartLevels = { engine: 0, tyres: 0, body: 0 };
/** Parts on the vehicle being driven; partLevels() tells what the player has bought. */
export const activeParts = (): PartLevels => (loan ? STOCK : partLevels(save.vehicle));

// The part's next level, for a vehicle the player owns.
export function buyPart(vehicle: string, part: PartId, price: number): boolean {
  const own = partLevels(vehicle);
  if (!ownsVehicle(vehicle) || own[part] >= PART_MAX || price > save.wallet) return false;
  save.wallet -= price; // not spend(): listeners must never see the money gone and the part missing
  save.parts[vehicle] = { ...own, [part]: own[part] + 1 };
  commit();
  return true;
}

export function selectVehicle(id: string) {
  if (!ownsVehicle(id) || save.vehicle === id) return;
  save.vehicle = id;
  commit();
}

export const ownsCosmetic = (id: string, price: number): boolean => price === 0 || save.cosmetics.includes(id);
export const equipped = (slot: Slot): string | undefined => save.equipped[slot];

export function buyCosmetic(slot: Slot, id: string, price: number): boolean {
  if (ownsCosmetic(id, price) || !spend(price)) return false;
  save.cosmetics.push(id);
  save.equipped[slot] = id;
  commit();
  return true;
}

// Owned without paying (rank gifts); does not equip.
export function grantCosmetic(id: string) {
  if (save.cosmetics.includes(id)) return;
  save.cosmetics.push(id);
  commit();
}

// null takes the slot off (back to stock).
export function equip(slot: Slot, id: string | null) {
  if (id === null) delete save.equipped[slot];
  else save.equipped[slot] = id;
  commit();
}
