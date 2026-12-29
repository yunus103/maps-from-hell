// S6 mission layer contract (lead-owned). Plain data and types: no three / DOM. Everything the missions modules,
// the shift hooks and the view (cutscene player, door figure) agree on lives here.
import type { L10n, LoadSoul, PackageKind, ShopTag } from '../types';

// ---------- Per-district tuning (distances, pay) ----------
// Later districts are much larger than Beşiktaş (~800 × 500 m): their legs grow, so these are per map, not constants.
export interface DistrictTuning {
  deliveryMin: number; // m, pickup + dropoff route the board aims for (lower end)
  deliveryMax: number; // m, upper end
  minDropoff: number; // m, shortest dropoff leg (pickup → door) for a normal order
  longMin: number; // m, shortest full route that may be labelled "long haul"
  farePerM: number; // ₺ per metre of route
}

// ---------- Twists ----------
// Existing: ex, chain, sarma, phone_dead. New (S6): kapici (customer out: hand it to the kapıcı / a neighbour),
// ekmek (extra stop at a bakery/grocer before the door), sepet (balcony: stop under it, the basket comes down),
// korna (honk once to call the customer down; honking more than KORNA_MAX makes a neighbour shout).
export type MissionTwist = 'kapici' | 'ekmek' | 'sepet' | 'korna';

// ---------- Order kinds on the board ----------
// Every OrderOffer may carry a `mission` tag (types.ts). Absent = plain procedural order.
export type MissionTag =
  | { kind: 'regular'; regular: RegularId; visit: number } // visit index 0..2, 3 = a comeback visit after the story
  | { kind: 'special'; special: SpecialId }
  | { kind: 'vehicle'; job: string; variant: string } // vehicleJobs.ts ids
  | { kind: 'big'; job: string }; // bigJobs.ts ids

export type RegularId = 'nermin' | 'riza' | 'sinan' | 'kemal' | 'eleni' | 'pinar' | 'kerem';
export type SpecialId = 'torun' | 'mac_gunu' | 'teklif' | 'pazarlik' | 'olta' | 'vapur' | 'duvak';

// A board card the active vehicle cannot take: shown greyed with the vehicle it needs and the pay it would bring.
export interface LockedCard {
  job: string;
  name: L10n;
  needs: string; // VehicleId of the cheapest vehicle that can take it
  pay: number; // ₺ fare + max tip, as it would be on that vehicle
  icon: string; // picture under public/
}

// ---------- Cutscenes ----------
// Five shared templates (S8 FTUE reuses them). Each scene is data: template + where + who says what.
export type CutsceneTemplate = 'door' | 'balcony' | 'shopfront' | 'incar' | 'spot';

// A hand-placed camera, for a scene that brings its own instead of an anchor's.
export interface CutsceneShot { p: [number, number, number]; look: [number, number, number]; fov: number }

export interface CutsceneBeat {
  speaker: string; // voice speaker key (tools/audio/voices.json) or 'yoldas'
  label: L10n; // subtitle name
  line: L10n;
  role?: string; // which character mark acts (turns/waves) while this beat plays; 'off' speaks off screen
  act?: string; // pedRig clip that character plays during the beat (phone, angry, clap, film…)
  face?: string; // YOLDAŞ's face on the phone in the picture (ui/yoldas/<face>.png), until the next beat with one
  shot?: CutsceneShot; // the camera swings over to this as the beat starts, and the figures turn to look there
  hold?: number; // s of silence on the picture after the beat
}

export interface CutsceneDef {
  id: string;
  template: CutsceneTemplate;
  // Where: a door / pickup anchor id (door, balcony, shopfront), a cutscene anchor id (spot) or none (incar).
  anchor?: string;
  // Extra characters for spots whose anchor has fewer marks: offset from the anchor's first mark (metres, its frame).
  extraMarks?: { role: string; dx: number; dz: number; heading: number; archetype: string }[];
  cast?: Record<string, string>; // role → ped archetype (world/pedCast ARCHETYPES)
  beats: CutsceneBeat[];
  maxSeconds?: number; // default 6
  shot?: CutsceneShot; // opening camera with `marks` as the figures, both used exactly as given; needs no anchor
  marks?: { role: string; p: [number, number, number]; archetype: string }[];
  stay?: boolean; // the last shot stays up behind the screen that follows, until the player is told to let go
}

// What the shift asks the view to play. The shift freezes its clocks until the view calls shift.cutsceneDone().
export interface CutsceneRequest {
  scene: CutsceneDef;
  doorAnchor?: string; // door/balcony/shopfront templates: the anchor resolved for this order
}

// ---------- Door micro-moment (every delivery) ----------
export interface DoorMoment {
  anchor: string | null; // DoorAnchor id (null on maps without anchors: the view puts the figure at the place)
  spot: 'door' | 'kapici' | 'basket';
  archetype: string; // ped archetype for the figure
  line: L10n | null;
  speaker: string; // customer_f | customer_m | regular speaker
  label: L10n;
}

// ---------- Cargo / vehicle jobs ----------
export interface VehicleJobVariant {
  id: string;
  item: { name: L10n; icon: string; package: PackageKind; shop: ShopTag | null; soul?: LoadSoul };
  phone?: L10n; // the customer's line when the order is taken
  door?: L10n; // their line at the door
}

export type JobRule =
  | { kind: 'plain' }
  | { kind: 'multiDrop'; stops: number } // several doors in a row, one order
  | { kind: 'deadline' } // hard time limit: cancelled at 1.0 × expected time instead of 2.5 ×
  | { kind: 'timeAttack' } // tip decays fast, early arrival pays a bonus
  | { kind: 'quiet' } // horn and hard hits cost tip
  | { kind: 'show' } // banked drift near the dropoff pays a bonus
  | { kind: 'via'; signatures: number }; // pass this many signature spots on the way

export interface VehicleJob {
  id: string;
  name: L10n;
  vehicles?: string[]; // VehicleIds that own it (non-cargo jobs)
  cargoTier?: number; // cargo jobs: any vehicle with cargoTier >= this
  payMul: number; // × the normal fare and tip (replaces the vehicle's fareMul bonus)
  timeMul?: number; // × expected time
  rule: JobRule;
  variants: VehicleJobVariant[];
}
