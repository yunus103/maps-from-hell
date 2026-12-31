// Persistent garage save: the wallet, owned vehicles and cosmetics, and what is equipped. Storage only; prices and
// rules live in vehicles.ts and cosmetics.ts.

import { isText, listOf, readRecord, recordOf, writeJSON } from '../storage';
import { cosmeticBought, partBought, vehicleBought } from './telemetry';

const KEY = 'mfh.garage.v1';

export type Slot = 'paint' | 'rim' | 'front' | 'mirror' | 'sticker' | 'roof' | 'horn' | 'face';
export type PartId = 'engine' | 'tyres' | 'body';
export type PartLevels = Record<PartId, number>; // 0 = stock
export const PARTS: PartId[] = ['engine', 'tyres', 'body'];
export const PART_MAX = 3;

// A car that was won, not bought (rewards.ts). It keeps its own paint: the one put on the others stays off it, and the
// other way round.
interface Won {
  color: string; // hex, its factory colour
  paint?: string; // cosmetic on top of it
}
interface Save {
  wallet: number;
  vehicles: string[]; // owned, besides the starter
  vehicle: string; // active
  cosmetics: string[]; // owned
  equipped: Partial<Record<Slot, string>>;
  parts: Record<string, Partial<PartLevels>>; // by vehicle
  won: Record<string, Won>; // by vehicle
}

function read(): Save {
  const s = readRecord<Save>(KEY, { wallet: 0, vehicles: [], vehicle: 'sedan', cosmetics: [], equipped: {}, parts: {}, won: {} });
  // The pat-pat was replaced by the taxi.
  const renamed = (id: string) => (id === 'patpat' ? 'taxi' : id);
  return {
    wallet: Math.max(0, Math.round(s.wallet)), vehicle: renamed(s.vehicle), vehicles: [...new Set(listOf(s.vehicles, isText).map(renamed))],
    cosmetics: listOf(s.cosmetics, isText), equipped: recordOf(s.equipped, isText), parts: s.parts,
    won: recordOf(s.won, (w): w is Won => isText((w as Won | null)?.color)),
  };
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

/** Owned without paying, in this factory colour; given again, it only changes the colour. Does not switch to it. */
export function grantVehicle(id: string, color: string) {
  if (ownsVehicle(id) && save.won[id]?.color === color) return;
  if (!ownsVehicle(id)) save.vehicles.push(id);
  save.won[id] = { ...save.won[id], color };
  commit();
}

// ---------- given by a code (codes.ts) ----------
export function giveVehicles(ids: string[]) {
  save.vehicles.push(...ids.filter((id) => !ownsVehicle(id)));
  commit();
}
/** Every part of every vehicle the player owns, at its top level. */
export function giveParts() {
  for (const id of ['sedan', ...save.vehicles]) save.parts[id] = { engine: PART_MAX, tyres: PART_MAX, body: PART_MAX };
  commit();
}

/** The factory colour of a car that was won, undefined for all others. */
export const wonColor = (vehicle: string): string | undefined => save.won[vehicle]?.color;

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
  partBought(vehicle, part, own[part] + 1, price);
  return true;
}

export function selectVehicle(id: string) {
  if (!ownsVehicle(id) || save.vehicle === id) return;
  save.vehicle = id;
  commit();
}

export const ownsCosmetic = (id: string, price: number): boolean => price === 0 || save.cosmetics.includes(id);
const ownPaint = (slot: Slot, vehicle: string): Won | undefined => (slot === 'paint' ? save.won[vehicle] : undefined);
/** What `vehicle` wears in this slot. Everything but the paint of a car that was won is shared by all of them. */
export function equippedOn(slot: Slot, vehicle: string): string | undefined {
  const own = ownPaint(slot, vehicle);
  return own ? own.paint : save.equipped[slot];
}
export const equipped = (slot: Slot): string | undefined => equippedOn(slot, activeVehicleId());
function wear(slot: Slot, id: string | undefined) {
  const own = ownPaint(slot, activeVehicleId());
  if (own) own.paint = id;
  else if (id) save.equipped[slot] = id;
  else delete save.equipped[slot];
}

export function buyCosmetic(slot: Slot, id: string, price: number): boolean {
  if (ownsCosmetic(id, price) || !spend(price)) return false;
  save.cosmetics.push(id);
  wear(slot, id);
  commit();
  cosmeticBought(id, price);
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
  wear(slot, id ?? undefined);
  commit();
}

/** For trying the daily track again from an earlier day (rewards.ts devTrack): what it gave goes back. */
export function takeBack(vehicle: string, items: string[]) {
  save.vehicles = save.vehicles.filter((id) => id !== vehicle);
  delete save.won[vehicle];
  if (save.vehicle === vehicle) save.vehicle = 'sedan';
  save.cosmetics = save.cosmetics.filter((id) => !items.includes(id));
  for (const slot of Object.keys(save.equipped) as Slot[]) if (items.includes(save.equipped[slot]!)) delete save.equipped[slot];
  commit();
}
