// Shared contracts between world, navigator, shift and UI. Change only in the integration step.

import type { CutsceneRequest, DoorMoment, LockedCard, MissionTag, MissionTwist } from './missions/contract';
import type { LoadLineId } from './loadLines';
import type { GoalLineId } from './goalLines';
import type { GoalResult } from './goalWatch';
import type { YoldasLineId } from './yoldasLines';

export type Lang = 'en' | 'tr';
export type L10n = { en: string; tr: string };
import type { CityId } from './cities';
import type { ShiftProgress } from './progression';
import type { LieTold, ShiftStory } from './shiftLog';
import type { RematchWon } from './rematch';
import type { Claim } from './rewards';
import type { WeekResult, WeekView } from './week';
import type { TurnCalls } from '../world/turnCalls';

// ---------- Road network (world) ----------

export type NodeId = number; // index into RoadGraph.nodes (order comes from the map data)
export type EdgeId = number;
export type DistrictId = 'mahalle' | 'carsi' | 'sahil' | 'sanayi' | 'meydan';
export type SpeedClass = 'alley' | 'street' | 'avenue'; // carriageway 8 | 10 | 12 m
export type BlockerKind = 'wall' | 'stairs' | 'bollards' | 'mural' | 'quay' | 'mosque' | 'teagarden' | 'market' | 'pit' | 'parking' | 'wedding' | 'van'; // world owns this union; extend freely with new trap set pieces
export type Turn = 'left' | 'right' | 'straight' | 'uturn';

// Per-shift fake streets. reroll() picks this layout's fakes from the candidate pool and rewrites every edge's
// fake/blocker/blockerX/blockerZ in place, shows/hides the set pieces and enables/disables their colliders.
// Same seed → same layout (Daily Route). Edge ids and the open-road topology never change.
export interface Traps {
  reroll(seed: number, opening?: boolean): void; // opening: the first week's layout, with the painted wall of the first lie
  building(): boolean; // a set piece in sight of a drive's start is still on its way
}

// World coordinates everywhere: metres, Y up, heading 0 = +Z (three.js frame, not Blender's).
// Junctions are discs: the junction zone is everything within `radius` of the node centre; an edge's own
// stretch is the part of its polyline outside both end discs. Roads may curve and slope; at most one edge
// joins any two nodes.
export interface RoadNode {
  id: NodeId;
  x: number;
  y: number; // road surface height at the centre
  z: number;
  radius: number; // junction zone radius (≥ half the widest incident carriageway)
  edges: EdgeId[]; // incident edges, open and fake
}

export interface RoadEdge {
  id: EdgeId;
  a: NodeId;
  b: NodeId;
  pts: [number, number, number][]; // centreline polyline from node a's centre to node b's centre, ≥ 2 points
  cum: number[]; // arc length at each pt; cum[0] = 0, cum[last] = length
  length: number; // along pts
  width: number; // carriageway width
  lanes: 1 | 2;
  name?: string; // on its blue plate; unnamed lanes have none
  oneWay: boolean; // true: legal direction is a→b only (traffic obeys it; the player and YOLDAŞ may not)
  speed: SpeedClass;
  district: DistrictId;
  ramp: boolean; // the jump ramp street: ambient agents never use it
  fake: boolean; // paved and looks like a road, but blocked mid-way; never part of a true route
  blocker: BlockerKind | null; // set when fake
  blockerT: number; // blocker centre as an arc-length fraction (0 at a, 1 at b)
  blockerX: number; // blocker centre when fake, else the edge's arc-length midpoint
  blockerZ: number;
}

// A point on an edge: t is an arc-length fraction, lateral is metres to the left of a→b travel (+ = left).
export interface EdgeSample {
  x: number;
  y: number;
  z: number;
  dirX: number; // unit tangent in a→b direction (XZ plane)
  dirZ: number;
}

export type RoadPos =
  | { kind: 'node'; node: NodeId }
  | { kind: 'edge'; edge: EdgeId; t: number } // t: 0 at a, 1 at b
  | { kind: 'off' };

export type ShopTag =
  | 'kebab' | 'lahmacun' | 'bakery' | 'grocer' | 'icecream' | 'pharmacy'
  | 'florist' | 'electronics' | 'petshop' | 'stationery';

export interface Place {
  id: number;
  edge: EdgeId; // never a fake edge
  t: number; // arc-length fraction
  side: 1 | -1; // +1 = on the left when driving a→b
  x: number; // zone centre, in the lane next to that curb
  y: number;
  z: number;
  // mechanic = sanayi repair stop; garage/dealer = economy placeholders. Only shop/home are order pickups/dropoffs.
  kind: 'shop' | 'home' | 'mechanic' | 'garage' | 'dealer';
  shop: ShopTag | null;
  name: L10n;
  district: DistrictId;
}

export interface Spawn {
  x: number;
  z: number;
  heading: number; // radians, 0 = +Z
}

export interface FtueSetup {
  spawn: Spawn;
  pickup: number; // Place id (Usta Kebap)
  dropoff: number; // Place id
  lieNode: NodeId; // intersection of the scripted lie
  lieExit: EdgeId; // fake edge YOLDAŞ sends the player into
}

export interface RoadGraph {
  nodes: RoadNode[];
  edges: RoadEdge[];
  places: Place[];
  openPlaces: Place[]; // those the honest route reaches in the current layout: a mural's street can hold a shop
  layout: number; // grows whenever streets close or open
  avoid: { node: NodeId; ein: EdgeId; exit: EdgeId } | null; // a turn the player has just mixed up: route.ts leads round it
  spawn: Spawn; // shift start
  ftue: FtueSetup;
  locate(x: number, z: number): RoadPos; // node if inside a junction disc (+ sidewalk), else nearest edge within width/2 + sidewalk
  sample(edge: EdgeId, t: number, lateral?: number, out?: EdgeSample): EdgeSample; // out: filled and returned (no allocation)
  nearestNode(x: number, z: number): NodeId;
  other(edge: EdgeId, node: NodeId): NodeId;
  dist(a: NodeId, b: NodeId): number; // true shortest path over non-fake edges; Infinity if unreachable
  distToPlace(node: NodeId, place: Place): number; // node → place along true roads
  placeDist(from: Place, to: Place): number;
  turn(from: NodeId, via: NodeId, to: NodeId): Turn; // driver's view arriving from `from`; uses the edges' tangents at `via`, not node centres
  calls: TurnCalls; // the same by street, with the angles and what can be mixed up
}

// ---------- Car snapshot (built by main.ts each frame) ----------

export interface CarSample {
  x: number;
  y?: number;
  z: number;
  vx: number;
  vz: number;
  heading: number; // atan2(fwd.x, fwd.z)
  speed: number; // m/s
  impact: number; // strongest car.stats.impact over this frame's physics steps (m/s)
  drifting: boolean;
  beta: number; // rad
  driftTime: number; // s
  nearMiss?: boolean; // a car or a pedestrian was passed very closely this frame
  ram?: boolean; // the battering ram counts: traffic it hits is flung away
}

// ---------- YOLDAŞ voice ----------

export type Mood =
  | 'neutral' | 'confused' | 'annoyed' | 'sarcastic' | 'passive_aggressive' | 'helpful'
  | 'deceptive' | 'impressed' | 'recalculating' | 'offended' | 'panic' | 'sad'
  | 'angry'; // YOLDAŞ at Küplere binmiş (portrait falls back to annoyed)

// YOLDAŞ v2 mood level: 0 Sakin, 1 Alıngan, 2 Sinirli, 3 Küplere binmiş (game/yoldas/mood.ts).
export type YoldasMood = 0 | 1 | 2 | 3;
// YOLDAŞ v2 lie types (game/yoldas/lies.ts).
export type LieKind = 'fake' | 'detour' | 'spite' | 'door';

export type LineId =
  | YoldasLineId // YOLDAŞ v2 lines (game/yoldasLines.ts)
  | LoadLineId // about the load on the way (game/loadLines.ts)
  | GoalLineId // the shift's dare done (game/goalLines.ts)
  | 'dir_left' | 'dir_right' | 'dir_straight' | 'dir_uturn' | 'dir_arrive_left' | 'dir_arrive_right'
  | 'then_left' | 'then_right' | 'then_arrive_left' | 'then_arrive_right' // second half of a merged call (navigator)
  | 'hes_left' | 'hes_right' | 'hes_straight' // tell: hesitation
  | 'sug_left' | 'sug_right' | 'sug_straight' // tell: "I would suggest"
  | 'pre_left' | 'pre_right' | 'pre_straight' // tell: suspiciously precise distance, param {d}
  | 'rhyme_left' | 'rhyme_right' | 'rhyme_straight' | 'rhyme_left_2' | 'rhyme_right_2' | 'rhyme_straight_2' // Rhyme Engine
  | 'rhyme_left_3' | 'rhyme_right_3' | 'rhyme_straight_3'
  | 're_recalc' | 're_recalc_sigh' | 're_crash_1' | 're_crash_2' | 're_crash_3' | 're_crash_mine'
  | 're_ignore_1' | 're_ignore_2' | 're_dodged' | 're_combo' | 're_late' | 're_cancel' | 're_mess'
  | 're_tip' | 're_five_star' | 're_two_star' | 're_one_star' | 're_suspended' | 're_towed' | 're_dead_end' | 're_drift_3'
  | 're_picked_up' // param {name}
  | 'two_taste' // a pair on the board as a one-time trial
  | 'two_taken' | 'two_first' | 'two_done' // two orders at once: accepted, one door done, both done
  | 're_crash_sorry' | 're_crash_count' // crash ladder (lines.ts crashLine); count: param {n}
  | 're_fake_own' | 're_fake_again' // fake road found without being sent there / the same one again
  | 're_mem_right' | 're_mem_wrong' // "last time you didn't trust me here…"
  | 're_detour_skip' | 're_premium_over' | 're_insured'
  | 're_addr_change' | 're_chain' | 're_phone_dead' | 're_phone_back' // order twists
  | 'ad_sponsor' // param {name}
  | 'conf_left' | 'conf_right' | 'conf_straight' // Confidence Meter, param {p}
  | 'crowd_left' | 'crowd_right' | 'crowd_straight' // Crowdsourced Routes
  | 'tz_left' | 'tz_right' | 'tz_straight' // Teyze Voice Pack
  | 'old_left' | 'old_right' | 'old_straight' // 1987 Map
  | 'mrg_left' | 'mrg_right' | 'mrg_straight' // Merge Update, persona 'b'
  | 'prem_locked' // Premium Trial nag
  // Fake-road hit per blocker kind: _mine = YOLDAŞ sent the car in (its fault), _own = the driver found it alone
  | 'fk_mural_mine' | 'fk_mural_own' | 'fk_quay_mine' | 'fk_quay_own' | 'fk_mosque_mine' | 'fk_mosque_own'
  | 'fk_teagarden_mine' | 'fk_teagarden_own' | 'fk_market_mine' | 'fk_market_own' | 'fk_pit_mine' | 'fk_pit_own'
  | 'fk_parking_mine' | 'fk_parking_own'
  | 'ftue_1' | 'ftue_2_left' | 'ftue_2_right' | 'ftue_3' | 'ftue_hint_tells' | 'ftue_pickup' | 'ftue_hired'
  | 'shift_start' | 'shift_board' | 'shift_evening' | 'shift_evening_low' | 'shift_end'
  | 'shift_fixed' // the first job of the shift is not a choice
  | 'week_reached' | 'week_missed' | 'week_bet'
  | 'ad_kebab' | 'ad_premium'
  | 'upd_reverse' | 'upd_sponsored' | 'upd_silent' | 'upd_rhyme' | 'upd_beta' | 'upd_ai' | 'upd_offline' | 'upd_traffic'
  | 'upd_confidence' | 'upd_crowd' | 'upd_premium' | 'upd_teyze' | 'upd_merge' | 'upd_ad'
  | 'upd_confessor' | 'upd_scenic' | 'upd_convoy' | 'upd_battery' | 'upd_night'
  | 'confess_calm' | 'confess_angry' // Confessor: admits the lie a moment later
  | 'scenic_view' | 'scenic_skip' // Scenic: praises her long way, or mourns the skipped one
  | 'convoy_near' | 'battery_low' | 'night_start' | 'night_late'
  // Courier cards picked (YOLDAŞ grumbles: they work against her)
  | 'prk_hunter' | 'prk_local' | 'prk_box' | 'prk_sahin' | 'prk_sweet' | 'prk_kasko' | 'prk_buddy' | 'prk_sanayi'
  | 'prk_credit' | 'prk_haggle' | 'prk_dede' | 'prk_ezber' | 'prk_fool' | 'prk_walls' | 'prk_greedy' | 'prk_last' | 'prk_weaver'
  | 'cut_in' // YOLDAŞ cutting herself off for a turn command
  | 're_crash_burst'; // several crashes in a few seconds

export type Persona = 'a' | 'b'; // Merge Update: two YOLDAŞ voices; 'a' is the usual one

export type SayPriority = 'nav' | 'react' | 'chatter';

export interface SayOptions {
  priority?: SayPriority; // default 'react'
  params?: Record<string, string | number>;
  hesitant?: boolean; // slower, lower rate (tell)
  ttl?: number; // s a reaction/chatter line may wait for the speaking slot (default: voice.ts REACT_TTL / CHATTER_TTL)
  persona?: Persona; // Merge Update: which of the two YOLDAŞ voices says it (absent = 'a')
  valid?: () => boolean; // still worth saying? Re-checked while it waits and while it plays; false drops it
  topic?: string; // reactions on one topic: the latest waiting one wins, a burst folds into the one playing
  then?: LineId; // said right after this line ends on its own (not when cut), with no gap: a merged nav call
  onPlay?: () => void; // the line started; never called if it was dropped
  ctx?: LineCtx; // the job the line is about: leaves out variants that don't fit it (see lines.ts fits())
  take?: number; // this variant of the line (0 = its text) instead of the next one in the bag
}

// ride: a passenger ride, so no package or food wording. handover: arriving at a package dropoff.
export interface LineCtx {
  ride: boolean;
  handover?: boolean;
  traffic?: boolean; // a crash into another vehicle
  loan?: boolean; // the week was reached with money from her safe
  missing?: number; // share of the week's target not earned
  hour?: number; // on the shift's clock
}

// A line variant; `only` keeps it to the jobs it fits: parcel = not on a passenger ride, handover = only when
// arriving at a package dropoff ("hand it over"), ride = only on a passenger ride, wall = not after hitting a vehicle,
// crashed = a parcel, in a shift that already saw a crash, earned = not after a loan out of her safe, far = a target
// missed by a lot, morning = in the morning, evening = as a night's work starts.
export type Variant = L10n & { only?: 'parcel' | 'handover' | 'ride' | 'wall' | 'crashed' | 'earned' | 'far' | 'morning' | 'evening' };

export type SpeakerKind = 'yoldas' | 'passenger' | 'customer' | 'mechanic';

export interface Speaker {
  kind: SpeakerKind;
  label: L10n; // subtitle tag, e.g. "Ayşe Teyze"
  pitch: number; // TTS pitch (YOLDAŞ 1.1)
  rate: number; // TTS rate (YOLDAŞ 1.05)
  lang?: Lang; // always speak this language, whatever the UI language (the tourist)
  voiceKey?: string; // pre-generated clip speaker key (tools/audio/voices.json); overrides the label lookup
  voiceRank?: number; // prefer the n-th system voice of the language (0 = YOLDAŞ's) so characters differ where the OS has several
}

export interface SayTextOptions {
  speaker?: Speaker; // default: YOLDAŞ
  mood?: Mood; // YOLDAŞ portrait mood; default 'neutral'
  emoji?: string; // Silent Mode subtitle; Silent Mode mutes only YOLDAŞ, never other speakers
  priority?: SayPriority; // default 'react'
  critical?: boolean; // like a CRITICAL LineId: waits behind anything, never dropped as stale
  params?: Record<string, string | number>;
  ttl?: number; // see SayOptions.ttl
  onPlay?: () => void; // the line started (spoken or shown as a subtitle); never called if it was dropped
  valid?: () => boolean; // see SayOptions.valid
  topic?: string; // see SayOptions.topic
}

export interface Subtitle {
  text: string; // already localised, params filled (emoji in Silent Mode)
  mood: Mood;
  speaker?: { kind: SpeakerKind; label: string }; // absent = YOLDAŞ; label already localised
}

export interface Voice {
  say(id: LineId, opts?: SayOptions): void;
  sayText(text: L10n, opts?: SayTextOptions): void; // free text (passengers, customers, new YOLDAŞ reactions) through the same queue
  current(): Subtitle | null; // what the HUD shows now
  setModifiers(m: ShiftModifiers): void;
  setPaused(p: boolean): void;
  stop(): void; // cancel speech and subtitle
  flush(): void; // context switch (cancel, continue): cut the current line and drop queued minor lines
  drop(id: LineId): void; // forget a queued line that is out of date
  update(dt: number): void; // expires subtitles, picks the next line
  // navigator: s until the next junction; chatter waits while it is close. room: s until her next call has to start, so
  // a longer line does not (Infinity = no call ahead).
  turnAhead(eta: number | null, room?: number): void;
  setWhisper(on: boolean): void; // YOLDAŞ keeps her voice down (a passenger sleeps)
  setMood(level: YoldasMood): void; // YOLDAŞ v2: picks the mood's cut-in phrases
}

// ---------- Navigator ----------

export type TargetKind = 'pickup' | 'dropoff';
export type TellKind = 'hesitate' | 'suggest' | 'precise' | 'glitch';
export type DecisionOutcome = 'followTruth' | 'followLie' | 'ignoreTruth' | 'dodgeLie' | 'ignoreLie';

export interface NavCommand {
  node: NodeId; // intersection the command is for (-1 for mid-edge arrive / u-turn)
  said: Turn | 'arrive'; // what YOLDAŞ says/shows (after a left/right swap update)
  meantEdge: EdgeId | null; // exit YOLDAŞ actually designates
  isLie: boolean; // meantEdge is not the true best exit
  tell: TellKind | null;
  arriveSide: 'left' | 'right' | null;
}

// Angles in degrees from straight on, left +.
export interface NavFork {
  way: number; // the street she sends the car into
  arms: number[]; // the others
}

export interface NavView {
  icon: Turn | 'arrive_left' | 'arrive_right' | 'recalc' | 'none';
  distance: number | null; // metres to the node (or place); null = hide
  distanceText: string | null; // formatted; "237.4 m" for the precise tell; null when hidden
  glitch: boolean; // icon glitch tell is playing
  trial?: number; // Premium Trial: s of perfect directions left
  locked?: boolean; // Premium Trial: this junction's direction is locked (icon 'none')
  fork?: NavFork | null; // the junction ahead as the phone draws it; null: no junction call
  street?: string | null; // name of the street she means, when her word fits two of them
  bend?: 'slight' | 'sharp' | null; // which of the two it is, when they share the name as well
  earnest?: boolean; // the real U-turn back after one for nothing: the same arrow twice would read as stuck
  target: TargetKind | null;
  mood: YoldasMood; // YOLDAŞ v2 mood level (mood meter, portrait)
  dest: { x: number; z: number } | null; // the REAL target place (destination pointer, pause map), never the wrong-door decoy
  car: { x: number; z: number; heading: number }; // last car sample (pointer bearing, pause map)
}

// Pause city map data (ui/pauseMap): fake streets to mark.
export interface NavMapInfo {
  discovered: EdgeId[]; // fake streets found this layout
  revealed: EdgeId[]; // undiscovered fake streets shown by ShiftModifiers.revealFakes
}

export interface NavScript {
  firstLine?: LineId; // replaces the first command's line after setScript when it is straight, else is said before it
  // One-shot scripted lie; the line matching the direction the arrow shows from the actual approach.
  forced?: { node: NodeId; exit: EdgeId; line: { left: LineId; right: LineId } };
  fakeHitLine?: LineId; // replaces re_crash_mine on the next fake-road hit
  via?: Place; // Sponsored Route: route past this place first (lies stay random)
  viaLine?: LineId; // said when passing `via`, param {name}
}

export type NavEvent =
  | { type: 'command'; command: NavCommand }
  // bend: only one way led on, so it says nothing about trust (no tip, no mood).
  // node -1: turned round in the street, as told.
  | { type: 'decision'; outcome: DecisionOutcome; node: NodeId; bend?: boolean }
  | { type: 'recalc' }
  | { type: 'fakeRoadHit'; edge: EdgeId; first: boolean; followed: boolean } // first = not yet discovered this shift; followed = YOLDAŞ sent the car in
  | { type: 'told'; command: NavCommand } // the command's line was handed to the voice
  | { type: 'mood'; level: YoldasMood; prev: YoldasMood } // YOLDAŞ mood level changed
  | { type: 'lie'; kind: LieKind; node: NodeId } // a lie was told (node -1 for wrong door)
  | { type: 'wrongDoor' } // the car reached the wrong-door decoy; routing now goes to the real place
  | { type: 'insider'; node: NodeId; card: boolean } // a happy YOLDAŞ gave a guaranteed-true insider call; card: only thanks to one
  | { type: 'adPassed'; name: L10n } // Sponsored Route: the car drove past the sponsor
  | { type: 'lieExposed'; kind: LieKind; caught: boolean }; // a detour/spite/door lie was followed (caught=false) or seen through (malfunction collection)

// What an unfinished shift keeps of her (shift.ts capture): the rest of the navigator starts afresh from where the car is.
export interface NavKept { heat: number; dry: number; driven: number; lieDue: boolean; greeted: boolean; followed: number; dodged: number }

export interface Navigator {
  setTarget(place: Place | null, kind: TargetKind | null, ride: boolean): void; // issues a fresh command
  setModifiers(m: ShiftModifiers): void;
  setScript(s: NavScript | null): void;
  reset(): void; // new shift: forget discovered fake roads and state
  relocate(): void; // car was teleported (R reset): re-route from wherever it lands
  upset(): void; // something about the job just made her angry (it changes the kind of her lies, not their number)
  setSeed(seed: number | null): void; // Daily Route: seeded lies/tells; null = Math.random
  save(): NavKept;
  load(k: NavKept): void; // after reset()
  update(dt: number, car: CarSample): NavEvent[];
  view(): NavView;
  mapInfo(): NavMapInfo;
  orderResult(r: 'onTime' | 'late' | 'cancelled'): void; // mood: a delivery or cancellation happened
  endShift(reason: EndReason): void; // saves the light cross-shift memory and the mood carry
}

// ---------- Shift / orders ----------

export type PackageKind = 'normal' | 'fragile' | 'urgent' | 'heavy' | 'passenger';
export type PassengerId = 'teyze' | 'abi' | 'plaza' | 'tourist' | 'grandpa' | 'bride' | 'student' | 'sleeper';
// Hidden order surprises (rolled when an order starts): ex = the dropoff changes mid-route; chain = at the dropoff the
// package goes back to the shop; sarma = teyze knows ONE real shortcut; phone_dead = YOLDAŞ dies, the passenger navigates.
export type OrderTwist = 'ex' | 'chain' | 'sarma' | 'phone_dead' | MissionTwist; // S6 twists: missions/contract.ts

export interface ItemDef {
  id: string;
  name: L10n;
  icon: string; // 'ui/orders/doner.png' (contains '/') or an emoji fallback
  package: PackageKind;
  shop: ShopTag | null; // null for passengers (picked up at a home)
  passenger?: PassengerId; // set iff package === 'passenger'
  soul?: LoadSoul; // what kind of load it is; absent: a plain box when fragile, a crate when heavy, else nothing special
}

// ---------- Loads (game/loads.ts) ----------

export type LoadSoul =
  | 'eggs' | 'glasses' | 'vase' | 'phone' | 'tv' | 'box' | 'parrot' | 'fish' | 'cat' // fragile
  | 'cake' | 'tiers' // slide in sharp turns
  | 'cone' // melts
  | 'crate' | 'machine' | 'printer' | 'melon'; // heavy

export interface LoadState {
  soul: LoadSoul;
  total: number;
  left: number; // pieces still fine: eggs, glasses, letters of the writing, tiers, scoops...
  lean: number; // -1..1, + = to the car's right: how far it slid, swings or rolled
  leanV: number;
  level: number; // 0..1: the cat's temper, the melted share of the cone
  on: boolean; // the washing machine is spinning, the TV is playing
  writing?: { en: [string, string]; tr: [string, string] }[]; // cake: its two lines of icing after 0, 1, 2... losses
  // loads.ts's own clocks
  time: number; // s aboard
  wait: number; // s until the next loss may happen
  next: number; // s until the machine or the TV switches
  turn: number; // smoothed sideways pull, m/s²
  heading: number | null;
  meltFrom: number | null; // order.elapsed at the pickup
}

// Something that happened to the load. hit: a crash; drop: it slid or swung too far, melted a step, or the cat struck;
// thump: the watermelon reached a side.
export interface LoadBeat {
  what: 'hit' | 'drop' | 'thump' | 'growl' | 'purr' | 'on' | 'off';
  lost: number; // pieces
  power: number; // 0..1
}
export type LoadArrival = 'fine' | 'battered' | 'mess';

export interface OrderOffer {
  id: number;
  item: ItemDef;
  pickup: Place;
  dropoff: Place;
  package: PackageKind;
  long: boolean; // "far + big tip" offer
  routeLength: number; // m, car → pickup → dropoff over true roads
  pickupLength?: number; // m, its first part
  expectedTime: number; // s, already scaled by modifiers
  baseFare: number;
  tipStart: number; // ₺ the running tip starts with (tip.ts)
  customer?: L10n; // who ordered (shown on the ticket); for passengers, the passenger's name
  note?: L10n; // flavour note: "Ring twice, the dog is asleep"
  crossing?: true; // to the other district: the note is the way there, not the customer's words
  twist?: OrderTwist;
  customerPortrait?: CustomerPortrait; // shop orders only; passengers have their own portraits
  mission?: MissionTag; // regular visit, special or vehicle job (missions/contract.ts); absent = procedural order
}

// Two cards of the board that share the way, for the rank that carries both at once (game/double.ts).
export interface PairOffer {
  orders: [OrderOffer, OrderOffer]; // the cards, with the time each needs on the shared round
  stops: number[]; // index into `orders`, per stop: both pickups, then both doors
  length: number; // m, the whole round
  bonus: number; // ₺ when both arrive
  taste?: true; // the one-time trial, before the rank that brings it
}

export type CustomerPortrait = 'aunt' | 'uncle' | 'woman' | 'office' | 'kid'; // ui/customers/<p>_{happy,angry}.png

// Why the car stands at the final door and the order is not delivered yet: the horn, the customer on the way down, the
// basket on its rope, or a stop (bread, extra door) that comes first.
export type DoorWait = 'horn' | 'coming' | 'basket' | 'stop';

export interface ActiveOrder {
  offer: OrderOffer;
  phase: 'toPickup' | 'toDropoff';
  elapsed: number; // s since accepted
  tip: number; // ₺, whole: the one running tip (tip.ts), paid as it stands at the door
  packageHealth: number; // 0..100 passenger patience; 100 otherwise
  load?: LoadState; // what is aboard (loads.ts); absent for passengers and plain parcels
  loadLoss: number; // ₺ of the tip the damaged load has cost so far
  passengerTip: number; // ₺ the passenger's reactions added (or cut); moves the star
  twistDone?: boolean; // the order's twist has happened
  ride?: RideFeel; // passenger rides, from boarding on (game/patience.ts)
  leaving?: number; // s since the passenger decided to get out: they do as soon as the car slows down
  doorWait?: DoorWait; // set every frame the delivery is held at the door, gone as soon as the car leaves
  insured?: boolean; // YOLDAŞ Insurance capped what a fake street she sent the car into cost the passenger
}

// What wears a passenger's patience, and how the ride feels to them right now.
export type PatienceCause = 'drift' | 'hit' | 'brake' | 'near';
export interface RideFeel {
  stage: 0 | 1 | 2; // fine, warned, angry
  hold: number; // s before patience may fall to the next stage
  cause: PatienceCause | null; // the last thing they minded
  n: number; // how many times they minded something
  calm: number; // s since then
  slide: number; // s of the current drift
  easy: number; // m/s: the speed if the car had braked gently
  hitLeft: number; // s the current crash still lasts
  hitPaid: number; // patience it has cost so far
}

export interface DeliveryResult {
  offer: OrderOffer;
  stars: number; // 1..5: the worse of time and how it arrived (passenger mood moves it ±1)
  fare: number; // baseFare, always paid
  tip: number;
  load?: LoadState;
  arrived?: LoadArrival; // with `load`
  late: boolean;
  condition: number; // 0..100 passenger patience at the door, else 100
  lateBy: number; // s past expectedTime, 0 when on time
  pair?: number; // ₺ on top: the second of two orders at once, and both arrived
  hired?: number; // the tutorial's: ₺ that went into the wallet, this pay and the hiring advance together; 0 = played again
  customerPortrait?: CustomerPortrait; // = offer.customerPortrait: UI shows <p>_happy (≥ 4★) / <p>_angry
}

export type UpdateId =
  | 'reverse_lr' | 'sponsored' | 'silent' | 'rhyme' | 'beta_voice' | 'ai' | 'offline' | 'confidence' | 'crowdsourced'
  | 'premium' | 'teyze_voice' | 'merge' | 'ad' | 'traffic' | 'confessor' | 'scenic' | 'convoy' | 'battery' | 'night'
  // The courier's own cards (family 'perk')
  | 'p_hunter' | 'p_local' | 'p_box' | 'p_sahin' | 'p_sweet' | 'p_kasko' | 'p_buddy' | 'p_sanayi' | 'p_credit'
  | 'p_haggle' | 'p_dede' | 'p_ezber' | 'p_fool' | 'p_walls' | 'p_greedy' | 'p_last' | 'p_weaver';

export type CardFamily = 'update' | 'perk'; // YOLDAŞ's update of the day (not a choice) / the courier's card (a power)
export type UpdateGroup = 'speech' | 'directions' | 'lies' | 'road'; // at most one update per group at a time

export interface ShiftModifiers {
  tipCap: number; // ₺ the running tip tops out at (combine: max)
  lieChanceMul: number;
  alwaysLie: boolean; // a lie at every junction that has one (codes.ts)
  tellChanceMul: number;
  callDistance: number; // m before the node at which a command is spoken
  swapLeftRight: boolean;
  silent: boolean;
  rhyme: boolean;
  betaVoice: boolean;
  hideDistance: boolean;
  sponsored: boolean; // the way leads past the shift's sponsor shop
  oldMap: boolean; // 1987 Map: old street names, more fake-street lies
  confidence: boolean; // lines state a (lying) % certainty
  crowd: boolean; // some directions are user comments
  premium: boolean; // perfect for a while, then some directions locked
  teyzeVoice: boolean; // landmark directions
  merge: boolean; // two personas alternate, one of them lies
  confessor: boolean; // she admits a lie a moment later
  scenic: boolean; // every lie is the long way round, and she praises the view
  convoy: boolean; // a slow honking wedding convoy crosses the player's way
  jam: boolean; // Live Traffic: crawling cars packed around the player
  battery: boolean; // her phone and the target arrow flicker
  ad: boolean; // a skippable ad covers her phone now and then
  night: boolean; // the shift runs from evening to dawn
  phoneDead: boolean; // per order (phone_dead twist): YOLDAŞ is silent and shows nothing
  driftCashMul: number; // × ₺ paid per banked drift point
  passengerMul: number; // × passenger tip reactions (both ways); > 1 also makes passenger offers likelier
  trafficMul: number; // × ambient traffic density
  // YOLDAŞ v2 hooks for wave-2 cards (combineUpdates: counts add, muls multiply, booleans OR)
  revealFakes: number; // undiscovered fake streets shown on the pause map
  insiderMul: number; // × insider-call chance
  // S5 card hooks
  safeBackMul: number; // × ₺ back from the safe per lie seen through
  safePaidMul: number; // × the safe when the week's target opens it
  wallPay: number; // ₺ per closed road hit for the first time
  nearMissPay: number; // ₺ per car passed closely without touching it
  lastOrderMul: number; // × what the last order of the shift pays
  packageDamageMul: number; // × what hits and turns do to the load
  carDamageMul: number; // × car health lost
  boostTimeMul: number; // × car drift-boost duration (flames and pops only, no push)
  mechanicMul: number; // × mechanic price per point
  repairBillMul: number; // × end-of-shift repair bill
  lieForgive: number; // per order: this many believed lies cost nothing
  tipDecayMul: number; // × how fast a late order's tip decays
  minimap: boolean; // driving minimap (a rank power)
}

export const BASE_MODIFIERS: ShiftModifiers = {
  tipCap: 120,
  lieChanceMul: 1,
  alwaysLie: false,
  tellChanceMul: 1,
  callDistance: 40,
  swapLeftRight: false,
  silent: false,
  rhyme: false,
  betaVoice: false,
  hideDistance: false,
  sponsored: false,
  oldMap: false,
  confidence: false,
  crowd: false,
  premium: false,
  teyzeVoice: false,
  merge: false,
  confessor: false,
  scenic: false,
  convoy: false,
  jam: false,
  battery: false,
  ad: false,
  night: false,
  phoneDead: false,
  driftCashMul: 1,
  passengerMul: 1,
  trafficMul: 1,
  revealFakes: 0,
  insiderMul: 1,
  safeBackMul: 1,
  safePaidMul: 1,
  wallPay: 0,
  nearMissPay: 0,
  lastOrderMul: 1,
  packageDamageMul: 1,
  carDamageMul: 1,
  boostTimeMul: 1,
  mechanicMul: 1,
  repairBillMul: 1,
  lieForgive: 0,
  tipDecayMul: 1,
  minimap: false,
};

export interface UpdateDef {
  id: UpdateId;
  name: L10n;
  desc: L10n; // what it does, one or two short lines
  line: LineId; // spoken when installed
  family: CardFamily;
  group?: UpdateGroup; // updates only
  upgradeOf?: UpdateId; // cards only: offered only while that card is held; replaces it
  felt?: L10n; // cards only: what the player is told the moment the card helps
  mods: Partial<ShiftModifiers>; // merge rules: updates.ts combineUpdates
}

export type GamePhase = 'title' | 'ftue' | 'board' | 'driving' | 'update' | 'cards' | 'paused' | 'continue' | 'shiftEnd' | 'week' | 'free' | 'city' | 'finale'; // week: the end of a week, after its last shiftEnd; finale: the last scene, then its end card
export type EndReason = 'time' | 'fired' | 'towed';

export interface ShiftSummary {
  reason: EndReason;
  deliveries: number;
  cancelled: number;
  fares: number;
  tips: number;
  discoveries: number;
  discoveryBonus: number;
  repairBill: number;
  safeCut?: number; // ₺ YOLDAŞ put into her safe this shift; absent in summaries stored by older builds
  total: number;
  trusted: number; // followTruth count
  liesDodged: number;
  liesFollowed: number;
  best: number; // all-time best total (storage)
  driftScore: number; // banked drift points this shift
  bestChain: number; // longest drift chain multiplier
  driftCash: number; // ₺ earned with drifts and near misses
  cardCash?: number; // ₺ the courier's cards paid
  spotCash?: number; // ₺ for landmarks passed for the first time
  bonusCash?: number; // ₺ the watchers paid (watchers.ts)
  repairs: number; // ₺ spent at the mechanic during the shift
  pedsHit: number;
  unranked: boolean; // a continue was used: records are not written
  bestDrift: number; // all-time best drift score (storage)
  unfinished: { item: ItemDef; phase: 'toPickup' | 'toDropoff'; both?: boolean } | null; // order still running when the shift ended; both: two of them
  daily?: number; // Daily Route number when this was a daily run
  rating: number; // courier rating at the end of the shift (0..5)
  // Garage wallet after this shift was banked, and any loss beyond it that was waived. Absent in summaries stored
  // by older builds.
  wallet?: number;
  forgiven?: number;
  progress?: ShiftProgress;
  hint?: L10n; // one-line teaser: the finale the next shift opens with
  repairFree?: boolean;
  record?: true; // beat an earlier best
  repairCapped?: boolean;
  city?: CityId;
  stars?: number;
  week?: WeekResult; // what this shift did to the week; absent on the Daily Route
  story?: ShiftStory; // absent in summaries stored by older builds, like `streak`
  streak?: number; // days in a row, this one included
  rematch?: RematchWon; // she was seen through where she had fooled the player before
  goal?: GoalResult; // the shift's dare (goalWatch.ts); absent when there was none
  reward?: Claim; // the day's reward, on the first shift or Daily Route of a day
}

export interface DailyStatus {
  day: number; // today's Daily Route number (UTC days since the epoch, starting at 1)
  played: boolean; // today's one attempt has been started
  summary?: ShiftSummary; // its result, once finished (absent if the attempt was abandoned)
  running: boolean; // it was left halfway and can go on
}

// The part of the day a shift covers (dayHours.ts), in hours; start + length may run past 24.
export interface DayHours { kind: 'long' | 'late' | 'early' | 'night'; start: number; length: number }

// A shift left halfway, as the title shows it.
export interface SavedRun { money: number; clockText: string; deliveries: number; at: Spawn }

export interface ShiftState {
  phase: GamePhase;
  pausedFrom: GamePhase | null;
  city: CityId;
  clock01: number; // share of the shift worked, 0..1
  hours: DayHours; // the part of the day it covers
  clockText: string; // "14:35"
  money: number;
  spent: number; // ₺ of the shift's takings that went into repairs: gone from `money`, still earned for the week
  rating: number; // 0..5
  health: number; // 0..100
  deliveries: number;
  safe: number; // ₺ in YOLDAŞ's safe: her cut of the tips she lied the player out of (game/week.ts keeps it between shifts)
  week: WeekView | null; // null outside the career (Daily Route, free drive, FTUE)
  order: ActiveOrder | null; // with two at once: whose stop comes next; it also carries the running tip
  second: ActiveOrder | null; // the other one of the two
  offers: OrderOffer[];
  pair: PairOffer | null; // board: two of the offers may be taken together
  activeUpdates: UpdateDef[]; // YOLDAŞ's updates in force, oldest first; the last one is today's
  cards: UpdateDef[]; // the courier's own
  cardChoices: UpdateDef[]; // phase 'cards': one of these
  carrying: boolean; // ...and they are last week's cards, one of them comes along
  sponsor: Place | null; // Sponsored Route: this shift's shop
  overtime: number | null; // s left to hand over what is aboard, once the day is over; null before that
  lastOrder: boolean; // the next delivery is the shift's last one and pays by the Last Order card
  mods: ShiftModifiers;
  summary: ShiftSummary | null;
  continueUsed: boolean;
  unranked: boolean;
  pendingEnd: EndReason | null; // set while phase === 'continue'
  daily: number | null; // Daily Route number of the running shift, null for a regular shift
  hiredPay?: number; // ₺ the tutorial that just ended put into the wallet, for the title after it
  repairFree: boolean; // first career shift: the mechanic and the end-of-shift bill are free
  locked: LockedCard | null; // board teaser the active vehicle cannot take (missions/vehicleJobs.ts)
  cutscene: CutsceneRequest | null; // playing: the shift's clocks are frozen until cutsceneDone()
}

// Why the running tip moved: a right turn, a lie seen through, a believed lie (half goes into the safe), a right call
// ignored, a believed lie the Trust Credit card paid for, damage to the load, the passenger, a vehicle job's own rule.
export type TipReason = 'truth' | 'dodge' | 'lie' | 'ignored' | 'forgiven' | 'load' | 'passenger' | 'job';
export type SafeReason = 'cut' | 'caught' | 'payout';

export type ShiftEvent =
  | { type: 'phase'; phase: GamePhase }
  | { type: 'target'; place: Place | null; kind: TargetKind | null; ride: boolean }
  | { type: 'navScript'; script: NavScript | null }
  | { type: 'mods'; mods: ShiftModifiers }
  | { type: 'placeCar'; spawn: Spawn }
  | { type: 'layout'; seed: number; daily?: boolean; opening?: boolean } // before a shift/FTUE/free drive starts: main calls traps.reroll(seed, opening) and nav.setSeed(daily ? seed : null)
  | { type: 'resumed'; her: NavKept } // after its 'layout': main calls nav.load
  | { type: 'respawn' } // continue accepted: car back on the nearest road, short damage grace; the order stays
  // more: the other one of two orders goes on, so the drive does not stop here
  | { type: 'pickedUp'; ride: boolean }
  | { type: 'delivered'; result: DeliveryResult; more?: boolean }
  | { type: 'cancelled'; pay: number; fled?: boolean; more?: boolean } // pay: ₺ for the road driven; fled: the passenger ran out of patience
  | { type: 'riderOut' } // the passenger is getting out before the door: their scene, then 'cancelled' with fled
  | { type: 'load'; beat: LoadBeat } // something happened to the load of the active order
  | { type: 'tip'; value: number; delta: number; reason: TipReason; why?: L10n } // ₺, the active order's tip after the change; why: in the load's own words
  | { type: 'safe'; value: number; delta: number; reason: SafeReason } // ₺ in the safe after the change
  | { type: 'money'; amount: number; reason: 'discovery' | 'drift' | 'nearMiss' | 'repair' | 'bonus'; full?: boolean } // repair: negative amount; full: this order pays no more for style
  | { type: 'overtime'; seconds: number; left?: L10n } // the day is over with something aboard; left: the second parcel, not picked up in time
  | { type: 'wallSpotted' } // the career's opening lie was seen through; its 'tip' event follows
  | Extract<HudFx, { type: 'toast' }> // from a watcher
  | { type: 'lieEnded'; lie: LieTold } // a lie was believed or seen through; its 'tip' event follows
  | { type: 'cardFelt'; card: UpdateDef; amount: number } // a held card just paid (₺) or helped (0)
  | { type: 'penalty'; amount: number; reason: 'pedestrian' } // rating points lost
  | { type: 'shiftEnd'; reason: EndReason }
  | { type: 'upset' } // an order YOLDAŞ takes personally: she is angry from here on
  | { type: 'cutscene'; req: CutsceneRequest } // view plays it, then calls shift.cutsceneDone()
  | { type: 'door'; moment: DoorMoment } // the customer appears at the door with one line
  | { type: 'doorClear' }; // hide the door figure

export interface Shift {
  readonly state: ShiftState;
  startsAt(): Spawn; // where the next career shift begins
  startFtue(): void; // phase 'ftue'
  startShift(): void; // full reset, phase 'city' (no run yet)
  pickCity(id: CityId): void; // phase 'city' only, open cities only: remembers the city, starts the run, → board
  startFree(spawn?: Spawn): void; // phase 'free'
  startDaily(): void; // today's seeded shift, phase 'board'; if today was already played: phase 'shiftEnd' with the stored summary
  dailyStatus(): DailyStatus;
  tellsOfCrash(edge: EdgeId): boolean; // this closed road ended the dearest lie of the shift so far: worth a photo
  toTitle(): void; // phase 'title'; a running shift is kept on disk
  keepWith(f: () => NavKept): void; // what the navigator adds to the kept shift
  save(): void; // the page is going away: the running shift goes to disk (it also saves itself, see SAVE_EVERY)
  savedRun(slot: 'career' | 'daily'): SavedRun | null; // a shift left halfway that can go on
  resumeRun(slot: 'career' | 'daily'): boolean; // 'title' → where it was left; false: it turned out broken and is gone
  endKeptRun(): void; // 'title' → shiftEnd: the career shift left halfway is closed as it stands
  paySpot(): number; // first pass by a landmark: ₺ paid (0 outside a career shift)
  pickOffer(index: number): void; // board → driving
  pickPair(): void; // board → driving with both orders of state.pair
  closeUpdate(): void; // update → cards, or board when no card is due
  pickCard(index: number): void; // cards → the next pick, or board
  nearMiss(): void; // the car passed traffic closely without touching it
  setPaused(p: boolean): void; // ftue/driving/free ↔ paused
  update(dt: number, car: CarSample): void; // no-op unless phase is ftue/driving/free
  onNavEvent(e: NavEvent): void;
  applyDamage(points: number): void; // ignored in ftue/free
  acceptContinue(): void; // 'continue' → car to ≥ 50 % or rating to ≥ 3.5, unranked, resume where the shift stopped (never in a daily)
  declineContinue(): void; // 'continue' → shiftEnd with the pending reason
  closeWeek(): void; // 'shiftEnd' of a week's last shift → 'week'
  startFinale(): void; // 'week', or 'title' to watch it again (last rank only) → 'finale'
  adjustTip(delta: number): void; // ₺ a passenger's reaction moves the active order's tip by (driving + order only)
  penalty(reason: 'pedestrian'): void; // driving only; shift owns the amount and a short cooldown; may fire
  addDrift(points: number, chain: number, near?: boolean): void; // a banked chain (driving only): summary tally + drift cash
  repair(points: number, cost: number): void; // mechanic (driving only): +health (cap 100), −money, then −wallet
  honk(): void; // horn pressed (driving): korna twist / neighbours
  skipResult(): void; // the player tapped the result away: no more waiting on the road (not in the FTUE)
  cutsceneDone(req?: CutsceneRequest, skipped?: boolean): void; // view finished or skipped the playing cutscene (req: which one)
  drain(): ShiftEvent[]; // events queued since the last drain (by any method)
}

export interface Damage {
  update(dt: number, impact: number, health: number): number; // returns health points lost; draws smoke by health
  reset(): void;
}

export interface Markers {
  set(place: Place | null, kind: TargetKind | null): void;
  update(dt: number, hidden?: boolean): void;
}

// ---------- UI ----------

export interface HudView {
  nav: NavView;
  subtitle: Subtitle | null;
  shift: ShiftState;
  speedKmh: number;
}

export interface Hud {
  update(v: HudView): void; // every frame; shows/hides parts by v.shift.phase
  event(e: NavEvent | ShiftEvent | HudFx): void; // toasts, flashes, shakes
}

export interface ScreenActions {
  startShift(): void;
  freeDrive(): void;
  pickOffer(index: number): void;
  pickPair(): void;
  closeUpdate(): void;
  pickCard(index: number): void;
  continueShift(): void; // main.ts runs the rewarded-ad hook, then shift.acceptContinue()
  declineContinue(): void;
  closeWeek(): void; // from the last shift of a week to the week's own screen
  playFinale(): void; // the final scene, and after it the end card
  resume(): void;
  quitToTitle(): void;
  setLang(l: Lang): void;
}

export interface Screens {
  render(state: ShiftState): void; // every frame; rebuilds DOM only when phase/offers/choices/lang change
}

// ---------- HUD effects (produced by gameplay modules, rendered by hud.ts) ----------

export type HudFx =
  | { type: 'toast'; text: L10n; params?: Record<string, string | number>; sub?: L10n; icon?: string; tone: 'good' | 'bad' | 'info'; ms?: number; stamp?: boolean } // icon: a file under ui/icons/ (has a '.'), a picture's path or an emoji; stamp: slammed on, for the rare good ones
  | { type: 'shake'; strength: number } // 0..1: HUD jolt + red edge flash
  | { type: 'pkgWobble'; strength: number } // 0..1: the load's drawing wobbles
  | { type: 'loadPop'; text: L10n } // a comic-book sound over the load's drawing: "Küt!"
  | { type: 'urgentTick'; level: 1 | 2 }; // tip/package cell pulse: 1 = half the time used, 2 = late

// ---------- Ambient city (world/city.ts) ----------

export type CityEvent =
  | { type: 'nearMiss'; target: 'car' | 'ped' }
  | { type: 'pedHit' }
  | { type: 'convoy' } // the wedding convoy came close, in view
  | { type: 'trafficHit'; impact: number }
  | { type: 'ram'; keep: number; impact: number }; // the battering ram threw a car: the player keeps this share of its speed (< 1)

// A pedestrian's shout (hook for voice / HUD); hey, scream, fist, grumble and stop already play their sounds.
// topic: the line set (game/npcLines.ts) when the shout has words; ped: stable id while the person exists.
export type CityBark = {
  kind: 'hey' | 'scream' | 'fist' | 'stop' | 'grumble' | 'simit';
  topic?: 'hit' | 'near' | 'horn' | 'pass' | 'stopTraffic' | 'gather' | 'argue';
  arch: string; kid: boolean; ped: number; x: number; z: number;
};

export interface City {
  update(dt: number, car: CarSample, live: boolean): CityEvent[]; // live = the car is simulated; events only then
  // ShiftModifiers.trafficMul; 0 = no moving traffic (FTUE). jam: crawling and packed; convoy: a wedding is out.
  setDensity(mul: number, jam?: boolean, convoy?: boolean): void;
  reset(x: number, z: number, heading?: number): void; // respawn moving agents at least ~40 m from (x, z)
  drainBarks(): readonly CityBark[]; // pedestrian shouts since the last call
  honk(x: number, z: number, heading: number): void; // the player's horn: pedestrians react
  setKeepOut(spots: readonly { x: number; z: number; r: number }[]): void; // no pedestrians drawn here (cutscene stage)
  setCarKeepOut(shot: ShotView | null): void; // no traffic drawn in this view up to its far distance (cutscene shot)
  speakerAt(who: SpeakerRef, out: { x: number; y: number; z: number }): boolean; // where an NPC line's speaker is now (above the head, the driver's window); false = gone
  bystander(x: number, z: number): SpeakerRef | null; // the grown-up pedestrian nearest a spot, if one is close: who a 'near' line is pinned on
}

// A camera view in plain numbers (a cutscene's held shot).
export type ShotView = { p: readonly number[]; look: readonly number[]; fov: number; aspect: number; far: number };

// ---------- Drift scoring (game/drift.ts) ----------

export interface DriftView {
  active: boolean; // a chain is running (drifting or inside the link window)
  points: number; // unbanked chain points (before chain × bonus)
  chain: number; // chain multiplier, 1..
  link01: number; // 1 while drifting, then counts down the link window
  angleDeg: number; // current |slip angle|
  bonusMul: number; // risk bonus applied on banking (fragile/heavy aboard), 1 = none
  shiftTotal: number; // banked total since the last reset
}

export type DriftEvent =
  | { type: 'driftChain'; chain: number } // chain level went up
  | { type: 'driftBank'; points: number; chain: number; total: number; near?: true } // total = points × chain × bonusMul
  | { type: 'driftLost'; points: number } // a crash ate the chain
  | { type: 'driftBonus'; kind: 'nearMiss' | 'park' | 'routeStyle'; points: number };

export interface DriftScore {
  update(dt: number, car: CarSample, state: ShiftState): DriftEvent[]; // scores only in 'driving' and 'free'
  onNavEvent(e: NavEvent): void;
  onShiftEvent(e: ShiftEvent): void;
  onCityEvent(e: CityEvent): void;
  view(): DriftView;
  reset(): void;
}

// ---------- Passengers (game/passengers.ts) ----------

export interface PassengerView {
  id: PassengerId;
  name: L10n;
  icon: string; // portrait path or emoji
  aboard: boolean; // false while waiting at the pickup
  mood: number; // 0..1: patience
  asleep: boolean;
  note: { text: L10n; tone: 'bad' | 'info' } | null; // takes the tagline's place: why patience fell, a character's own counter
  wants: Turn | 'photo' | null; // the passenger's current direction call, or a photo stop; null = none
  tipDelta: number; // ₺ added/cut by this passenger so far
}

export interface PassengerDirector {
  update(dt: number, car: CarSample, state: ShiftState): void; // reactions; calls shift.adjustTip
  onNavEvent(e: NavEvent): void; // 'command' → competing call for the same junction
  onShiftEvent(e: ShiftEvent): void; // pickedUp / delivered / cancelled
  view(): PassengerView | null; // null when the active order is not a passenger
  reset(): void;
}

// ---------- Mechanic stop (game/mechanic.ts) ----------

export type MechanicState = 'stop' | 'repairing' | 'full' | 'broke';

export interface MechanicView {
  name: L10n;
  state: MechanicState; // stop = in the zone, not yet stopped
  health: number;
  spent: number; // ₺ this visit
  pricePerPoint: number;
}

export interface Mechanic {
  update(dt: number, car: CarSample, state: ShiftState): HudFx[];
  view(): MechanicView | null; // null unless the car is in a mechanic zone during 'driving'
}

// ---------- Package feedback (game/packageFx.ts) ----------

export interface PackageFx {
  update(dt: number, car: CarSample, state: ShiftState): HudFx[]; // condition/time feedback for the active order
  onShiftEvent(e: ShiftEvent, state: ShiftState): HudFx[]; // pickedUp / load / delivered
  onNavEvent(e: NavEvent): void; // the parrot repeats her calls, her mood picks its words
}

// ---------- Traffic driver shouts (world/trafficBrain.ts -> world/npcVoice.ts) ----------

// hit: the player rammed the car; near: a close pass, or a cut-off that made it brake hard.
// seed: picks the driver's voice (stable while the car lives). female: the kadın sürücü car.
export type DriverYell = { topic: 'hit' | 'near'; vehicle: 'car' | 'taxi' | 'dolmus' | 'moto'; seed: number; x: number; z: number; female?: boolean };
// Who says an NPC line, for its speech bubble: a pedestrian (CityBark.ped), a traffic car's driver (DriverYell.seed),
// or someone in the crowd near a spot (the kadın sürücü shout is at that car, not by its driver).
export type SpeakerRef = { kind: 'ped'; id: number } | { kind: 'car'; seed: number } | { kind: 'near'; x: number; z: number };
