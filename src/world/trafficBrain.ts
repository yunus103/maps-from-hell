import type { CarSample, CityEvent, DistrictId, DriverYell, RoadGraph } from '../game/types';
import { CLASS_RANK, CLASS_SPEED, UTURN_RUN, createLanes, laneId, type Path } from './trafficPaths';
import { hyp } from '../hyp';
import { streetLife } from '../game/dayHours';
import { activeVehicle } from '../game/vehicles';

// Ambient traffic logic without rendering or physics (traffic.ts draws it and owns the Rapier bodies;
// tools/trafficSim.ts runs it headless).
//
// Cars live in a bubble around the player: they spawn only out of view at its edge on lanes heading in, and
// despawn only out of view, far away and behind the player. Each car drives a shortest route to a goal node,
// claims junctions (higher street class first, otherwise yield to the right; conflicting paths never share a
// junction) and has a personality. Anything surprising is telegraphed with blinkers / hazards / brake lights,
// and a small director spaces the special events the player can see.

// female: the kadın sürücü car (rare, a bit hesitant; someone shouts at it when the player tangles with it).
// wedding: a car of the honking convoy (Wedding Season update).
export type Persona = 'normal' | 'aggressive' | 'dolmus' | 'taxi' | 'parker' | 'courier' | 'female' | 'wedding'; // truck: add here
export type Blink = 0 | 1 | 2 | 3; // off, left, right, hazards
type Special = 'none' | 'curb' | 'uturn' | 'park';
type Mode = 'drive' | 'knocked' | 'wreck';

// ---------- tuning ----------
const BUBBLE = 175; // m: spawn ring outer radius
const SPAWN_MIN = 100; // spawn ring inner radius
const SPAWN_EVERY = 0.15; // s between spawn attempts
const SPAWN_CLEAR = 12; // m from any other car
const RESET_MIN = 40; // reset() fills the bubble from here out (a scene cut: no view test)
const DESPAWN_R = 195;
const SURPLUS_R = 120; // over the target count: despawn from here out
const STUCK_FAR = 60; // a car stuck this long (STUCK_T) despawns from here out
const STUCK_T = 25;
const WRECK_FAR = 50;
const NEAR_SEEN = 30; // m: always counts as seen (the chase camera swings)
const UNSEEN_T = 1; // s out of view before a car may despawn (the camera can swing back)
const BEHIND_COS = 0.5; // "behind" = outside ±60° of the player's heading
const LOOK = 40; // m of forward scan
const ACCEL = 2.8;
const SOFT_DECEL = 3.5;
const HARD_DECEL = 9;
const RING_SPEED = 5.5;
const RING_GAP = 3;
const RING_HOLD = 4;
const RING_PATIENCE = 5; // s waiting to enter a busy ring before taking a tighter gap
const RING_GAP_TIGHT = 1.2; // s // m: an entering car's nose waits this far up the entry curve from the ring
const NARROW = 9; // m: two-way streets narrower than this are entered one at a time at the mouth
const NARROW_CLEAR = 8; // m from the junction a car coming out keeps the mouth
const MOUTH_PATIENCE = 2; // s
const STARVE_T = 5; // s at a stop line before the cross traffic holds back for this car // s: entering cars leave circulating cars at least this
// Lateral moves (lane changes, curb stops, merging back after a knock or a residual offset onto a junction path)
// are steered: the heading relative to the lane/path (`rel`) turns at most KAPPA per metre driven (less when fast,
// see Drive.aLat) up to REL_MAX off it. Nothing moves sideways without moving forward, so the heading never jumps.
const KAPPA = 0.22; // 1/m: tightest steering curvature (≈ 4.5 m radius)
const REL_MAX: [number, number] = [0.5, 0.18]; // rad off the lane at walking pace, at ≥ 12 m/s
const APPROACH_DECEL = 2.5; // m/s² planned for slowing into curves
// Moto couriers filter past queues and double parkers where the road leaves room (see filter()).
const SPLIT_SLOW = 2.5; // m/s: a blocker slower than this is worth filtering past
const SPLIT_START = 12; // m: ... when this close
const SPLIT_LOOK = 30; // m ahead the corridor must be free
const SPLIT_CLEAR = 0.35; // m between the moto and anything beside it
const SPLIT_EDGE = 0.45; // m kept from the carriageway edge
const SPLIT_SIGNAL = 0.5; // s of blinker before pulling out
const SPLIT_SPEED = 4.5; // m/s past standing traffic
const SPLIT_REL = 3; // m/s faster than the moving queue beside it
const SPLIT_END = 3; // m before the stop line a filtering moto waits beside the queue
const SPLIT_GIVE_UP = 5; // s waiting there before merging back like any car
const YIELD_GAP = 1.2; // m short of an announced crossing band a yielding car stops
const YIELD_LANE = 1.5; // m beside a car's flank a person still covers its lane
const EXIT_ROOM = 2; // m: a crossing closer than its length + this past a junction keeps a car out of the box
const TELEGRAPH = 1.3; // s of blinker / hazards before a manoeuvre
const BLINK_AHEAD = 30; // m before a junction the turn signal comes on
const COMMIT_HOLD = 4; // s stopped while holding a junction claim before giving it back
const DEADLOCK_T = 6;
// Spillback: a queue backs up into a junction box, so a car stands in the box behind a chain that ends at moving
// traffic (no cycle for the deadlock breaker). Unseen, it squeezes on after BOX_STUCK_T; cars waiting at the line
// behind it take another exit after REROUTE_T.
const BOX_STUCK_T = 8;
const REROUTE_T = 8;
const GHOST_T = 2.5; // deadlock breaker, only with nobody watching: ignore other cars this long
const BACK_MAX = 4; // m a car backs up to break a deadlock in view
const GIVE_WAY_T = 3; // s it then waits for the others
const STANDOFF = 3; // s blocked by the player before backing up
const BACK_TIME = 2.5;
const BACK_SPEED = 2;
const BACK_OUT_SPEED = 3; // m/s reversing out of the player
const HIT_IMPACT = 3;
const KNOCK_IMPACT = 5; // m/s: hard enough to knock the car loose (dynamic body)
const KNOCK_T = 2.5;
const KNOCK_LIFT = 0.6; // m/s up on a knock, so it skips instead of grinding
// The battering ram (CarSample.ram) at speed: the player does not crash into a car but goes through it. Just before they
// meet, the car stops being solid for the player (ghost) and is thrown up and to the freer side, tumbling; the player only
// loses the share `keep` leaves out. Numbers run from RAM_FAST to RAM_FULL, the player's speed at the hit.
const RAM_FAST = 8.5; // m/s
const RAM_FULL = 28;
const RAM_CLOSING = 3; // m/s: a softer touch is a bump, whatever the speed
const RAM_AHEAD = 0.25; // s before the hit it turns ghost
const RAM_AGAIN = 0.8; // s until the same car can be thrown again
const RAM_LEVEL = 1.2; // m: higher above the player than this it is in the air
const RAM_ON = [10, 19]; // m/s the way the player drives
const RAM_SIDE = [4, 7]; // m/s out of the lane
const RAM_UP = [4.5, 9.8]; // m/s; the lift comes early, so that 60 km/h already looks like something
const RAM_ROLL = [3, 6]; // rad/s over its long side: about once round
const RAM_DIVE = [0.5, 1.5]; // rad/s over its length
const RAM_YAW = [1, 2.5]; // rad/s
const RAM_ROOM = 18; // m of free way looked for on either side
const RAM_KIND = {
  car: { keep: [0.9, 0.82], throw: 1, spin: 1 },
  dolmus: { keep: [0.75, 0.66], throw: 0.85, spin: 0.6 },
  moto: { keep: [0.95, 0.92], throw: 1.05, spin: 1.2 },
}; // keep: of the player's speed, from a soft to a RAM_CLOSED hit
const RAM_CLOSED = 40; // m/s
const RAM_IMPACT = [0.6, 5, 20]; // what the hit counts as for damage, sparks and sound: × closing speed, at least, at most
// A slower hit throws the car a little, one of RAM_HARD m/s of impact furthest. Capped: it has to stay in its street.
const RAM_HARD = 14; // m/s of impact
const RAM_PUSH = 1.9; // × impact, m/s away from the player on top of the car's own speed
const RAM_SPEED_MAX = 27; // m/s
const RAM_LIFT = [1.5, 3.2]; // m/s up, softest to hardest
const RAM_SPIN = [1.5, 5]; // rad/s
// It only throws what it touched: the boxes this close (m, and s on top of the frame for what they have parted since at the
// speed of the impact), and the player pushed away from that side of the car (cosine), not from a wall.
const RAM_TOUCH = 0.2;
const RAM_PARTED = 0.015;
const RAM_PUSHED = 0.6;
const RAM_CORNER = 0.7; // m between two sides' gaps: either may have been the one hit
const RAM_FELL = 25; // m below where it was hit: off the map, taken away
// Going dynamic only after the hit makes the first frame feel like a wall: a car the player is about to hit
// hard goes dynamic a step or two early, keeping its own velocity.
const PRE_RANGE = 12; // m
const PRE_CLOSING = 5; // m/s closing speed
const PRE_T = [0.06, 0.12]; // s ahead checked
const PRE_MAX = 4; // candidates per frame
const LOOSE_T = 0.5; // s an early-dynamic car waits for the hit before rejoining traffic
const RECOVER_T = 1.3;
const WRECK_RETRY = 3; // s between a wreck's attempts to rejoin
// m from the player's centre to a car's box: a corner-to-corner crash is ~2.5, so 2.5 missed some. Only the
// nearest car in reach takes the hit (hitId).
const HIT_REACH = 3.2;
const HIT_STOP = 3;
const NEAR_SPEED = 8;
const NEAR_GAP = 1.3;
const NEAR_CONFIRM = 0.4;
const NEAR_COOLDOWN = 3;
// Driver shouts (DriverYell): one per car per YELL_CD (a hit still gets its own after a near-miss shout). A cut-off
// is the player ahead within CUT_GAP, moving, making this car brake hard from above CUT_SPEED.
const YELL_CD = 10; // s
const CUT_SPEED = 6; // m/s
const CUT_GAP = 8; // m
const PLAYER_HALF_W = 0.93;
const PLAYER_HALF_L = 2.25;
const PLAYER_CLEAR = 0.35; // m kept from the player's box sideways
const PLAYER_EDGES = [
  [PLAYER_HALF_L, PLAYER_HALF_W, -PLAYER_HALF_L, PLAYER_HALF_W],
  [-PLAYER_HALF_L, PLAYER_HALF_W, -PLAYER_HALF_L, -PLAYER_HALF_W],
  [-PLAYER_HALF_L, -PLAYER_HALF_W, PLAYER_HALF_L, -PLAYER_HALF_W],
  [PLAYER_HALF_L, -PLAYER_HALF_W, PLAYER_HALF_L, PLAYER_HALF_W],
];
const BACK_ROOM = 0.6; // m kept behind a reversing car
const PLAYER_STILL = 1; // m/s: slower than this the player counts as parked
const PLAYER_ROUND_T = 1.5; // s stopped behind a parked player before going round it
const OT_SIGNAL = 1.0;
const OT_BACK_GAP = 4; // m past the obstacle before pulling back in
// Live Traffic: the whole pool packed into a small bubble and crawling. Cars may appear on screen too, as long as a
// building hides them, or the street ahead of a player faster than the traffic would run empty.
const JAM_BUBBLE = 115; // m
const JAM_SPAWN_MIN = 30;
const JAM_CLEAR = 8; // m between two cars at the spawn
const JAM_AHEAD = 0.75; // of the spawns go to the streets the player is about to drive
const JAM_HOPS = 3; // streets ahead
const JAM_ONCOMING = 0.35; // of those; the rest queue in the player's own direction
const JAM_DESPAWN_R = 135;
const JAM_PACE = 0.32; // of a car's cruise
// Wedding Season: one convoy, never far from the player.
const CONVOY = 4; // cars; fewer on a small pool
const CONVOY_STEP = 8; // m from one car to the next at the spawn
const CONVOY_RING: [number, number] = [45, 130]; // m from the player at the spawn
const CONVOY_AHEAD = 80; // m: a route goes to the junction nearest to this far ahead of the player...
const CONVOY_STRAY = 0.4; // ...or somewhere else this often
const CONVOY_RETRY = 0.4; // s between spawn attempts
const CONVOY_HORN: [number, number] = [0.5, 2.2]; // s between horns
const CONVOY_SEEN = 38; // m: this close it counts as met
const CONVOY_CD = 45; // s between two such events
const DISTRICT_W: Record<DistrictId, number> = { carsi: 1.3, meydan: 1.3, sahil: 1, mahalle: 0.8, sanayi: 0.75 };

type Drive = {
  speed: [number, number]; // × street class cruise
  headway: number; // s
  minGap: number; // m bumper to bumper when stopped
  accel: number;
  honkAfter: number;
  honkChance: number;
  honkCd: number;
  yieldMax: number; // s at a stop line before ignoring right-of-way (never conflicts in the junction)
  gapTake: number; // m: a priority car farther than this from its stop line is ignored (0 = never)
  otClear: number; // m of free oncoming lane needed to overtake a stopped car
  aLat: number; // m/s² of lateral acceleration it takes curves with
};
const DRIVE: Record<Persona, Drive> = {
  normal: { speed: [0.85, 1], headway: 1.3, minGap: 2.5, accel: ACCEL, honkAfter: 3, honkChance: 0.3, honkCd: 7, yieldMax: 2.5, gapTake: 0, otClear: 70, aLat: 3 },
  parker: { speed: [0.85, 1], headway: 1.3, minGap: 2.5, accel: ACCEL, honkAfter: 3, honkChance: 0.3, honkCd: 7, yieldMax: 2.5, gapTake: 0, otClear: 70, aLat: 3 },
  dolmus: { speed: [0.9, 1], headway: 1.1, minGap: 2.2, accel: 2.4, honkAfter: 2, honkChance: 0.5, honkCd: 6, yieldMax: 2, gapTake: 0, otClear: 70, aLat: 2.4 },
  aggressive: { speed: [1.05, 1.15], headway: 0.7, minGap: 1.4, accel: 3.8, honkAfter: 1.2, honkChance: 0.75, honkCd: 4, yieldMax: 1, gapTake: 10, otClear: 50, aLat: 4.2 },
  taxi: { speed: [1, 1.1], headway: 0.9, minGap: 1.8, accel: 3.4, honkAfter: 1.5, honkChance: 0.6, honkCd: 5, yieldMax: 1.5, gapTake: 6, otClear: 55, aLat: 3.6 },
  courier: { speed: [1.05, 1.2], headway: 0.8, minGap: 1.2, accel: 3.6, honkAfter: 1, honkChance: 0.5, honkCd: 4, yieldMax: 1.5, gapTake: 8, otClear: 50, aLat: 4 },
  wedding: { speed: [0.45, 0.45], headway: 0.9, minGap: 1.8, accel: 2.4, honkAfter: 1, honkChance: 1, honkCd: 2, yieldMax: 1.5, gapTake: 0, otClear: 200, aLat: 2.4 },
  female: { speed: [0.75, 0.88], headway: 1.7, minGap: 3, accel: 2.2, honkAfter: 4, honkChance: 0.1, honkCd: 10, yieldMax: 3.5, gapTake: 0, otClear: 90, aLat: 2.4 },
};
const AGGRESSIVE_SHARE = 0.18;
const PARKER_SHARE = 0.15;
const FEMALE_SHARE = 0.06; // of plain cars, and only while no other kadın sürücü is about (the first one comes early)

// Specials: per-car timers (s between attempts) and stop lengths.
const DOLMUS_EVERY: [number, number] = [20, 35];
const DOLMUS_STOP: [number, number] = [3, 4.5];
const TAXI_EVERY: [number, number] = [25, 50];
const TAXI_UTURN_SHARE = 0.5; // of a taxi's attempts; the rest are curb stops
const TAXI_STOP: [number, number] = [4, 6];
const PARK_EVERY: [number, number] = [35, 80];
const PARK_STOP: [number, number] = [8, 14];
const CURB_ROOM = 25; // m of lane left needed for a curb stop
// Director: special events (U-turn, double parking) near the player.
const DIRECTOR_R = 150; // m: events farther out are free
const DIRECTOR_GAP = 35; // s between any two near the player
const DIRECTOR_CD: Record<'uturn' | 'park', number> = { uturn: 120, park: 50 };
const DIRECTOR_FRONT = 3; // s × player speed (min 30 m) straight ahead stays clear
const UTURN_MIN_WIDTH = 10;

const rnd = (rand: () => number, r: [number, number]) => r[0] + rand() * (r[1] - r[0]);
const wrap = (a: number) => Math.atan2(Math.sin(a), Math.cos(a));

const clamp = (x: number, a: number, b: number) => Math.min(b, Math.max(a, x));

export interface TrafficView {
  visible(x: number, y: number, z: number, r: number): boolean; // camera frustum within view distance
  covered?(x: number, y: number, z: number): boolean; // a building stands between the camera and a car there
  room?(x: number, y: number, z: number, dx: number, dz: number, max: number): number; // m free of walls that way (unit vector)
}

export interface TCar {
  id: number;
  kind: 'car' | 'dolmus' | 'moto';
  slot: number; // instance slot in its kind's mesh
  persona: Persona;
  wed: number; // place in the wedding convoy (0 = the bride's car), −1 none; kept after a crash, for the ribbons
  halfL: number;
  halfW: number;
  active: boolean;
  gen: number; // bumped on every spawn: a new car in this slot
  mode: Mode;
  visible: boolean;
  unseenT: number;
  edge: number;
  dir: 1 | -1;
  s: number;
  lat: number; // m right of the centreline (travel frame); on a path: m right of the path
  latGoal: number;
  rel: number; // rad: heading relative to the lane/path tangent, + = pointing right of travel
  path: Path | null; // junction or U-turn path being driven
  pathD: number;
  pathNode: number; // node of the claimed junction, −1 when none
  committed: boolean;
  next: number;
  nextDir: 1 | -1;
  nextPath: Path | null;
  route: number[];
  ri: number;
  cruise: number;
  speed: number;
  prevSpeed: number;
  x: number;
  y: number;
  z: number;
  heading: number;
  pitch: number;
  blink: Blink;
  braking: boolean;
  blocker: number; // car index blocking this one, −1 none, −2 the player, −3 a pedestrian crossing
  waitT: number; // s stopped not by choice
  lineT: number; // s waiting at a stop line
  holdT: number; // s stopped while holding a junction claim
  ignoreAi: number;
  hornCd: number;
  blockP: number;
  blockedT: number;
  backT: number; // s of reversing left (reverse lights)
  intoP: boolean; // reversing out of the player (or making room for a car that is): keeps trying while boxed in
  giveWayT: number; // s holding still after backing up for a deadlock
  hitStop: number;
  nearCd: number;
  yellCd: number; // s until this driver shouts again
  hitYellCd: number; // s until a hit makes it shout again
  nearPending: number;
  special: Special;
  phase: number;
  spT: number; // special: phase timer, or time to the next attempt when 'none'
  ot: number; // overtake: 0 none, 1 signal, 2 out, 3 back in; 4 a moto filtering
  splitLat: number; // filtering: lateral spot (travel frame)
  otT: number;
  otPast: number; // s the obstacle's rear is passed at
  otStart: number; // s where it would draw level with the obstacle
  knockT: number;
  recoverT: number;
  upright: boolean;
  // set on a knock for traffic.ts: impulse velocity (m/s) and yaw spin (rad/s)
  kvx: number;
  kvz: number;
  kspin: number;
  kvy: number;
  struck: boolean; // the player actually hit it since it went dynamic
  flung: boolean; // the ram has just thrown it: traffic.ts gives its body the kv* once, whether it was loose or not
  flungY: number; // m, where
  kwx: number; // rad/s, tumbling when thrown (world axes)
  kwz: number;
  vx: number; // m/s while loose
  vz: number;
  ghost: boolean; // not solid for the player, who has the ram and is about to throw it, or just has
  ramT: number; // s until the ram can throw it again
  yielding: boolean; // braking for an announced crossing (setYields)
}

// A crossing traffic must yield to: `s` m along the edge from its node a, `halfWidth` m either side of it; `lat`
// (m left of a→b, optional): where the person is across the street (without it every lane counts as covered).
export type YieldObstacle = { edge: number; s: number; halfWidth: number; lat?: number };

export interface TrafficStats {
  spawns: number;
  despawns: number;
  resetFills: number;
  deadlocks: number;
  deadlockWait: number; // s summed over broken deadlocks
  deadlockMax: number;
  ghosts: number; // deadlocks broken by squeezing through (only ever with every member unseen)
  boxStuck: number; // unseen cars stuck in a junction box by spillback that squeezed on
  reroutes: number; // cars that gave up waiting behind a stuck box and took another exit
  splits: number; // moto couriers filtering past a blocker
  splitsSeen: number;
  reversals: number; // deadlocks broken by one car backing up
  specials: { t: number; type: 'uturn' | 'park' | 'curb'; visible: boolean }[];
  knocks: number;
  preKnocks: number; // went dynamic ahead of a predicted hard hit
  wrecksUnhit: number; // wrecks among cars that went dynamic early and were never hit
  recovered: number;
  wrecks: number;
}

export type BrainOptions = {
  cars: number; // car pool
  dolmus: number; // dolmuş pool
  base: number; // cars at density 1 (QUALITY.traffic)
  carDims: { halfL: number; halfW: number };
  dolmusDims: { halfL: number; halfW: number };
  motos?: number; // moto courier pool (after the dolmuşes)
  motoDims?: { halfL: number; halfW: number };
  isTaxi: (slot: number) => boolean; // the car pool's taxi model slots
  curbFree?: (edge: number, side: 1 | -1, sA0: number, sA1: number) => boolean;
  rand?: () => number;
};

export function createTrafficBrain(graph: RoadGraph, opt: BrainOptions) {
  const rand = opt.rand ?? Math.random;
  const L = createLanes(graph);
  const { nodes, edges } = graph;
  const occ: number[][] = nodes.map(() => []); // cars claiming each junction
  const avenueNode = nodes.map((n) => n.edges.some((id) => edges[id].speed === 'avenue'));
  const motos = opt.motos ?? 0;
  const pool = opt.cars + opt.dolmus + motos;
  const convoySize = Math.min(CONVOY, Math.max(2, Math.floor(opt.cars / 3)));
  const cars: TCar[] = [];
  for (let i = 0; i < pool; i++) {
    const kind = i < opt.cars ? 'car' : i < opt.cars + opt.dolmus ? 'dolmus' : 'moto';
    const dims = kind === 'car' ? opt.carDims : kind === 'dolmus' ? opt.dolmusDims : opt.motoDims!;
    const slot = kind === 'car' ? i : kind === 'dolmus' ? i - opt.cars : i - opt.cars - opt.dolmus;
    cars.push({
      id: i, kind, slot, persona: kind === 'dolmus' ? 'dolmus' : kind === 'moto' ? 'courier' : opt.isTaxi(slot) ? 'taxi' : 'normal', wed: -1,
      halfL: dims.halfL, halfW: dims.halfW, active: false, gen: 0, mode: 'drive', visible: false, unseenT: 0,
      edge: 0, dir: 1, s: 0, lat: 0, latGoal: 0, rel: 0, path: null, pathD: 0, pathNode: -1, committed: false,
      next: 0, nextDir: 1, nextPath: null, route: [], ri: 0, cruise: 8, speed: 0, prevSpeed: 0,
      x: 0, y: -50, z: 0, heading: 0, pitch: 0, blink: 0, braking: false,
      blocker: -1, waitT: 0, lineT: 0, holdT: 0, ignoreAi: 0, hornCd: 0, blockP: 0, blockedT: 0, backT: 0, intoP: false, giveWayT: 0,
      hitStop: 0, nearCd: 0, yellCd: 0, hitYellCd: 0, nearPending: 0, special: 'none', phase: 0, spT: 0, ot: 0, otT: 0, otPast: 0, otStart: 0, splitLat: 0,
      knockT: 0, recoverT: 0, upright: true, kvx: 0, kvz: 0, kspin: 0, kvy: 0, struck: false, flung: false, flungY: -Infinity, kwx: 0, kwz: 0, vx: 0, vz: 0, ghost: false, ramT: 0, yielding: false,
    });
  }
  const stats: TrafficStats = {
    spawns: 0, despawns: 0, resetFills: 0, deadlocks: 0, deadlockWait: 0, deadlockMax: 0, ghosts: 0, boxStuck: 0, reroutes: 0, splits: 0, splitsSeen: 0, specials: [],
    knocks: 0, preKnocks: 0, wrecksUnhit: 0, reversals: 0, recovered: 0, wrecks: 0,
  };

  let time = 0;
  let density = 1;
  let jam = false;
  let jamEdges: number[] = []; // the player's street and those ahead of it
  let convoy = false;
  let convoyT = 0; // s to the next spawn attempt
  let convoyHornT = 0;
  let convoySeenT = 0;
  let hour = 9;
  let px = graph.spawn.x;
  let pz = graph.spawn.z;
  let pfx = 0;
  let pfz = 1;
  let pSpeed = 0;
  let district: DistrictId = 'meydan';
  let districtT = 0;
  let spawnT = 0;
  let cut = false; // reset() ran this frame: a density change now belongs to the scene cut
  const director = { near: -Infinity, uturn: -Infinity, park: -Infinity };
  let honks: { x: number; z: number }[] = [];
  let events: CityEvent[] = [];
  let yells: DriverYell[] | null = null;
  let live = false;
  let hitId = -1; // the car the player hit this frame (nearest in HIT_REACH, with the ram among those it touched), -1 = none
  // The player's speed (x, z) now and after each of its last two changes: an impact is reported up to one change late.
  const speeds = [0, 0, 0, 0, 0, 0];
  let femaleDue = true; // the first plain car spawned in a live shift is the kadın sürücü
  let yields: readonly YieldObstacle[] = [];

  const P = (c: TCar) => DRIVE[c.persona];
  const big = (c: TCar) => c.kind === 'dolmus'; // large vehicles (truck later) keep out of alleys
  const dist2P = (x: number, z: number) => (x - px) ** 2 + (z - pz) ** 2;
  // Outside ±60° of the player's heading (rule 1's "behind").
  const behind = (x: number, z: number) => {
    const d = Math.sqrt(dist2P(x, z)) || 1;
    return ((x - px) * pfx + (z - pz) * pfz) / d < BEHIND_COS;
  };
  const despawnable = (c: TCar, far: number) => c.unseenT > UNSEEN_T && dist2P(c.x, c.z) > far * far && behind(c.x, c.z);

  // ---------- density ----------
  const target = () => Math.min(convoy ? pool - convoySize : pool, Math.max(0, Math.round(opt.base * density * streetLife(hour, 0.3, 0.35) * DISTRICT_W[district])));

  function districtAt(x: number, z: number): DistrictId {
    const p = graph.locate(x, z);
    if (p.kind === 'edge') return edges[p.edge].district;
    if (p.kind === 'node') return edges[nodes[p.node].edges[0]].district;
    return district;
  }

  // Streets within `hops` junctions ahead of the player, its own first.
  function streetsAhead(hops: number): number[] {
    const p = graph.locate(px, pz);
    if (p.kind === 'off') return [];
    const out = p.kind === 'edge' ? [p.edge] : [];
    let front = p.kind === 'node' ? [p.node] : [edges[p.edge].a, edges[p.edge].b].filter((n) => (nodes[n].x - px) * pfx + (nodes[n].z - pz) * pfz > 0);
    for (let h = 0; h < hops; h++) {
      const next: number[] = [];
      for (const n of front) {
        for (const id of nodes[n].edges) {
          if (out.includes(id) || !L.usable(id)) continue;
          out.push(id);
          next.push(edges[id].a === n ? edges[id].b : edges[id].a);
        }
      }
      front = next;
    }
    return out;
  }

  // ---------- placement ----------
  function place(c: TCar) {
    if (c.path) {
      const q = L.pathPoint(c.path, c.pathD);
      c.x = q.x - q.dz * c.lat; // right of travel is (−dz, dx)
      c.y = q.y;
      c.z = q.z + q.dx * c.lat;
      c.heading = Math.atan2(q.dx, q.dz) - c.rel;
      const y2 = L.pathPoint(c.path, Math.min(c.pathD + 1.5, c.path.len)).y;
      const y1 = L.pathPoint(c.path, Math.max(c.pathD - 1.5, 0)).y;
      c.pitch = Math.atan2(y2 - y1, 3);
      return;
    }
    const e = edges[c.edge];
    const s = Math.min(Math.max(c.s, 0), e.length);
    const y0 = L.lanePoint(e, c.dir, Math.max(s - 1.5, 0), c.lat).y;
    const y1 = L.lanePoint(e, c.dir, Math.min(s + 1.5, e.length), c.lat).y;
    const q = L.lanePoint(e, c.dir, s, c.lat);
    c.x = q.x;
    c.y = q.y;
    c.z = q.z;
    c.heading = Math.atan2(q.dx, q.dz) - c.rel;
    c.pitch = Math.atan2(y1 - y0, 3);
  }

  // ---------- routing ----------
  function pickGoal(from: number): number {
    let best = -1;
    let bestScore = -1;
    for (let k = 0; k < 5; k++) {
      const n = Math.floor(rand() * nodes.length);
      if (n === from) continue;
      const d = hyp(nodes[n].x - nodes[from].x, nodes[n].z - nodes[from].z);
      const score = d * (avenueNode[n] ? 1.6 : 1) * (0.6 + rand() * 0.8);
      if (score > bestScore) [best, bestScore] = [n, score];
    }
    return best;
  }

  // The convoy keeps crossing the player's way.
  function convoyGoal(from: number): number {
    if (rand() < CONVOY_STRAY) return pickGoal(from);
    const x = px + pfx * CONVOY_AHEAD, z = pz + pfz * CONVOY_AHEAD;
    let best = -1;
    for (let n = 0; n < nodes.length; n++) {
      if (n !== from && (best < 0 || hyp(nodes[n].x - x, nodes[n].z - z) < hyp(nodes[best].x - x, nodes[best].z - z))) best = n;
    }
    return best;
  }

  // Sets next / nextDir / nextPath for the junction at the end of the current lane, re-planning when needed.
  function planNext(c: TCar) {
    const e = edges[c.edge];
    const node = L.endNode(e, c.dir);
    const want = c.route[c.ri];
    const valid = want !== undefined && L.usable(want) && nodes[node].edges.includes(want) && L.legal(want, node) && want !== c.edge;
    if (!valid) {
      c.ri = 0;
      c.route.length = 0;
      for (let k = 0; k < 4 && !c.route.length; k++) {
        const goal = c.persona === 'wedding' ? convoyGoal(node) : pickGoal(node);
        if (goal >= 0) L.route(node, c.edge, goal, big(c), c.route);
      }
      // Whoever leads plans for the cars behind.
      if (c.persona === 'wedding') for (const o of cars) if (o.active && o.persona === 'wedding' && o.wed > c.wed) o.route.push(...c.route);
      if (!c.route.length) {
        // Nowhere legal to go but back: dead end (or every exit fake / wrong way).
        const legal = nodes[node].edges.filter((id) => id !== c.edge && L.usable(id) && L.legal(id, node));
        const roomy = legal.filter((id) => !big(c) || edges[id].speed !== 'alley');
        const exits = roomy.length ? roomy : legal;
        c.route.push(exits.length ? exits[Math.floor(rand() * exits.length)] : c.edge);
      }
    }
    c.next = c.route[c.ri];
    const ne = edges[c.next];
    c.nextDir = c.next === c.edge ? (-c.dir as 1 | -1) : ne.a === node ? 1 : -1;
    c.nextPath = L.junctionPath(e, c.dir, c.next, c.nextDir);
  }

  // ---------- junctions ----------
  function rightOf(c: TCar, o: TCar, node: number) {
    const n = nodes[node];
    const q = L.lanePoint(edges[c.edge], c.dir, L.sEnd(edges[c.edge], c.dir), 0);
    const ux = q.dx, uz = q.dz;
    const vx = o.x - n.x, vz = o.z - n.z;
    const l = hyp(vx, vz) || 1;
    // Right of travel is (−uz, ux).
    return (-uz * vx + ux * vz) / l > 0.35;
  }

  function hasPriority(o: TCar, c: TCar, node: number) {
    const ro = CLASS_RANK[edges[o.edge].speed];
    const rc = CLASS_RANK[edges[c.edge].speed];
    if (ro !== rc) return ro > rc;
    if (L.roundabout[node]) return false; // only cars already circulating have priority there
    return rightOf(c, o, node);
  }

  function claim(c: TCar, node: number) {
    c.committed = true;
    c.pathNode = node;
    occ[node].push(c.id);
  }
  function release(c: TCar) {
    if (c.pathNode >= 0) {
      const list = occ[c.pathNode];
      const i = list.indexOf(c.id);
      if (i >= 0) list.splice(i, 1);
    }
    c.committed = false;
    c.pathNode = -1;
    c.holdT = 0;
  }

  // May c enter the junction now? Sets c.blocker to whoever it waits for.
  function tryCommit(c: TCar): boolean {
    if (!L.usable(c.next) && c.next !== c.edge) planNext(c);
    if (!c.nextPath) planNext(c);
    const e = edges[c.edge];
    const node = L.endNode(e, c.dir);
    const mine = c.nextPath!;
    const ghost = c.ignoreAi > 0;
    if (!ghost && L.roundabout[node]) {
      // Roundabout: many cars circulate at once (following handles spacing); give way to the ring.
      const k = ringBusy(c, node, mine, ringGap(c));
      if (k >= 0) {
        c.blocker = k;
        return false;
      }
    }
    if (!ghost && !L.roundabout[node]) {
      // Someone kept waiting at this junction too long (an alley onto a busy street): let them in first.
      for (const w of cars) {
        if (w === c || !w.active || w.committed || w.path || w.lineT < STARVE_T || w.lineT <= c.lineT || !w.nextPath) continue;
        if (L.endNode(edges[w.edge], w.dir) !== node || !L.conflict(w.nextPath, mine)) continue;
        c.blocker = w.id;
        return false;
      }
      for (const id of occ[node]) {
        const o = cars[id];
        const op = o.path ?? o.nextPath;
        if (op && L.conflict(op, mine)) {
          c.blocker = id;
          if (c.lineT > REROUTE_T && o.path && o.speed < 0.5) reroute(c, node);
          return false;
        }
      }
      // Don't block the box: room on the exit lane.
      const ne = edges[c.next];
      const room = L.sStart(ne, c.nextDir) + c.halfL * 2 + 3;
      for (const o of cars) {
        if (o === c || !o.active || o.path || o.edge !== c.next || o.dir !== c.nextDir) continue;
        if (o.s < room && o.speed < 3) {
          c.blocker = o.id;
          if (c.lineT > REROUTE_T) reroute(c, node); // its exit street is backed up: go another way
          return false;
        }
      }
      // Narrow two-way street: wait at the mouth while someone coming out of it is in the way of our turn
      // (unless they have been standing still a while: they are waiting for us).
      if (!ne.oneWay && ne.width < NARROW) {
        const back = -c.nextDir as 1 | -1;
        const end = L.sEnd(ne, back);
        for (const o of cars) {
          if (o === c || !o.active || o.path || o.edge !== c.next || o.dir !== back || end - o.s > NARROW_CLEAR) continue;
          if ((o.speed < 0.2 && c.lineT > MOUTH_PATIENCE) || pathGap(c, o, mine, 0) === Infinity) continue;
          c.blocker = o.id;
          return false;
        }
      }
    }
    // A crossing just past the junction: wait at the line, not in the box.
    for (const y of yields) {
      if (y.edge !== c.next) continue;
      const ne = edges[c.next];
      const into = (c.nextDir > 0 ? y.s : ne.length - y.s) - y.halfWidth - L.sStart(ne, c.nextDir);
      // Too close past the junction to wait clear of the box, or closer than c could stop once through it.
      const stop = (c.speed * c.speed) / (2 * SOFT_DECEL) + YIELD_GAP + c.halfL;
      if (into < c.halfL * 2 + EXIT_ROOM || mine.len + into < stop) {
        c.blocker = -3;
        return false;
      }
    }
    if (!ghost) {
      // Right of way among cars about to enter (at a roundabout only the ring has it).
      if (!L.roundabout[node] && (c.lineT < P(c).yieldMax || occ[node].length)) {
        for (const o of cars) {
          if (o === c || !o.active || o.mode !== 'drive' || o.path || o.committed) continue;
          const oe = edges[o.edge];
          if (L.endNode(oe, o.dir) !== node || (o.edge === c.edge && o.dir === c.dir)) continue;
          if (o.next === c.edge && o.nextDir !== c.dir) continue; // it waits for us to come out of our street
          const dO = L.sEnd(oe, o.dir) - o.s;
          if (dO > 25 || (o.speed > 0.5 ? dO / o.speed > 3.5 : dO > o.halfL + 1)) continue;
          if (P(c).gapTake > 0 && dO > P(c).gapTake) continue;
          if (!o.nextPath) planNext(o);
          if (!hasPriority(o, c, node) || !L.conflict(o.nextPath!, mine)) continue;
          // A priority car that has itself waited longer than its patience goes first; otherwise the longest
          // waiter breaks a four-way standoff.
          if (o.lineT > c.lineT || c.lineT < P(c).yieldMax) {
            c.blocker = o.id;
            return false;
          }
        }
      }
    }
    claim(c, node);
    return true;
  }

  // Waited long at the line behind a car stuck in the box: take another exit whose path is clear of everyone
  // in the junction (the route is re-planned from there).
  function reroute(c: TCar, node: number) {
    if (c.persona === 'wedding') return; // the convoy stays together
    const e = edges[c.edge];
    for (const id of nodes[node].edges) {
      if (id === c.edge || id === c.next || !L.usable(id) || !L.legal(id, node) || (big(c) && edges[id].speed === 'alley')) continue;
      const p = L.junctionPath(e, c.dir, id, edges[id].a === node ? 1 : -1);
      if (occ[node].some((k) => { const op = cars[k].path ?? cars[k].nextPath; return op !== null && L.conflict(op, p); })) continue;
      c.route.length = 0;
      c.route.push(id);
      c.ri = 0;
      c.lineT = 0;
      stats.reroutes++;
      planNext(c);
      return;
    }
  }

  // The gap an entering car needs: tighter once it has waited a while (a steady ring stream never leaves 3 s).
  const ringGap = (c: TCar) => (Math.max(c.lineT, c.waitT) > RING_PATIENCE ? RING_GAP_TIGHT : RING_GAP);

  // Another car in the roundabout whose path reaches our merge point within `window` s (or is on it now).
  function ringBusy(c: TCar, node: number, p: Path, window: number): number {
    const m = p.raw1;
    const ex = p.pts[m * 3], ez = p.pts[m * 3 + 2];
    for (const id of occ[node]) {
      const o = cars[id];
      const op = o.path ?? o.nextPath;
      if (o === c || !op || op.inLane === p.inLane) continue;
      const oD = o.path ? o.pathD : L.sEnd(edges[o.edge], o.dir) - o.s;
      for (let i = 0; i < op.cum.length; i++) {
        if ((op.pts[i * 3] - ex) ** 2 + (op.pts[i * 3 + 2] - ez) ** 2 > 9) continue;
        const ahead = o.path ? op.cum[i] - oD : op.cum[i] + oD;
        if (ahead > -(o.halfL + 2) && ahead / Math.max(o.speed, 2.5) < window) return id;
        break;
      }
    }
    return -1;
  }

  // ---------- scanning ----------
  // Nearest obstacle ahead: bumper gap in m and who (car index, −2 player, −1 none).
  const scanOut = { gap: LOOK, who: -1 };
  function scan(c: TCar, car: CarSample) {
    scanOut.gap = LOOK;
    scanOut.who = -1;
    const fx = Math.sin(c.heading);
    const fz = Math.cos(c.heading);
    if (c.ignoreAi <= 0) {
      for (const o of cars) {
        if (o === c || !o.active) continue;
        const dx = o.x - c.x;
        const dz = o.z - c.z;
        if (Math.abs(dx) > LOOK + 6 || Math.abs(dz) > LOOK + 6) continue;
        let gap: number;
        const inLane = o.mode === 'drive' && !o.path;
        // Lateral gap counts where either car is heading, so a car merging in is an obstacle from the start.
        const latGap = Math.min(Math.abs(o.lat - c.lat), Math.abs(o.latGoal - c.lat), Math.abs(o.lat - c.latGoal));
        if (!c.path && inLane && o.edge === c.edge && o.dir === c.dir && o.s > c.s && latGap < wide(c) + wide(o) - 0.2) {
          gap = o.s - c.s - c.halfL - o.halfL; // same lane: arc length, robust on curves
        } else if (!c.path && o.path && o.path.inLane === laneId(c.edge, c.dir)) {
          gap = L.sEnd(edges[c.edge], c.dir) - c.s + o.pathD - c.halfL - o.halfL; // leader already in the junction
        } else if (c.path && o.path === c.path && o.pathD > c.pathD) {
          // Same junction path (a near-full lap of a roundabout can also pass close to itself).
          gap = Math.min(o.pathD - c.pathD - c.halfL - o.halfL, pathGap(c, o, c.path, c.pathD));
        } else if (c.path && c.special === 'none' && inLane && o.edge === c.next && o.dir === c.nextDir && Math.abs(o.lat - L.laneOff(edges[o.edge])) < 1.6) {
          gap = c.path.len - c.pathD + o.s - L.sStart(edges[o.edge], o.dir) - c.halfL - o.halfL; // just out of it
        } else if (c.path && o.path && c.path.inLane >= 0 && o.path.inLane === c.path.inLane && o.pathD < c.pathD) {
          continue; // came in behind us from the same lane: ours to lead (a long lap passes close to its own entry)
        } else if (c.path && o.path && c.pathNode >= 0 && o.pathNode === c.pathNode && L.roundabout[c.pathNode]
          && o.path.inLane !== c.path.inLane && o.pathD < o.path.cum[o.path.raw1] - o.halfL - RING_HOLD + 1) {
          continue; // held on its own entry curve, clear of the ring (one ahead on ours is followed below)
        } else {
          // Through a junction the path itself is the corridor (a straight one sweeps across waiting cars).
          const p = c.path ?? (c.committed ? c.nextPath : null);
          gap = p ? pathGap(c, o, p, c.path ? c.pathD : c.s - L.sEnd(edges[c.edge], c.dir)) : Infinity;
          const along = dx * fx + dz * fz;
          const left = dx * fz - dz * fx;
          const oncoming = Math.cos(o.heading - c.heading) < -0.5;
          const narrow = oncoming && c.ot === 0 && o.ot === 0; // oncoming traffic in its own lane passes close by
          // (Not for a car in c's own lane beside its line: lane coordinates judged that above, a straight line misreads
          // curved streets.)
          const sameLane = !c.path && inLane && o.edge === c.edge && o.dir === c.dir;
          if (!c.path && !sameLane && along > 0 && Math.abs(left) <= (narrow && Math.abs(o.rel) < 0.08 ? 1.0 : wide(c) + wide(o) - 0.25)) gap = Math.min(gap, along - c.halfL - o.halfL);
          if (gap === Infinity) continue;
        }
        if (gap < scanOut.gap) {
          scanOut.gap = gap;
          scanOut.who = o.id;
        }
      }
    }
    const front = hyp(car.x - (c.x + fx * c.halfL), car.z - (c.z + fz * c.halfL));
    // A moving player near the nose stops c outright; a standing one is judged by its box (c may need to drive out).
    const gap = front < 3.2 && pSpeed > PLAYER_STILL ? 0 : playerGap(c, car);
    if (gap < scanOut.gap) {
      scanOut.gap = gap;
      scanOut.who = -2;
    }
    return scanOut;
  }

  // The player's whole box, whatever its heading (parked across the lane, half on the curb, dropped in by a
  // teleport): bumper gap to the nearest bit of it inside c's corridor ahead, 0 when touching, Infinity if clear.
  function playerGap(c: TCar, car: CarSample) {
    const dx = car.x - c.x, dz = car.z - c.z;
    if (dx * dx + dz * dz > (LOOK + PLAYER_HALF_L + c.halfL) ** 2) return Infinity;
    const fx = Math.sin(c.heading), fz = Math.cos(c.heading);
    const ux = Math.sin(car.heading), uz = Math.cos(car.heading);
    const corridor = c.halfW + PLAYER_CLEAR;
    const cAlong = dx * fx + dz * fz;
    if (cAlong < -c.halfL - PLAYER_HALF_L || Math.abs(dx * fz - dz * fx) > corridor + PLAYER_HALF_L) return Infinity; // nowhere near the corridor
    // Already past its middle: c drives on out of it (backing up is for a player ahead, see intoPlayer).
    if (cAlong < 0) return Infinity;
    const from = -c.halfL;
    let best = Infinity;
    // Perimeter points ~0.5 m apart: corners (a, b) = (±halfL, ±halfW) walked edge by edge.
    for (let k = 0; k < 4; k++) {
      const [a0, b0, a1, b1] = PLAYER_EDGES[k];
      const n = k % 2 ? 4 : 9;
      for (let i = 0; i < n; i++) {
        const a = a0 + ((a1 - a0) * i) / n;
        const b = b0 + ((b1 - b0) * i) / n;
        const px = dx + ux * a + uz * b;
        const pz = dz + uz * a - ux * b;
        const along = px * fx + pz * fz;
        if (along > from && Math.abs(px * fz - pz * fx) < corridor) best = Math.min(best, along - c.halfL);
      }
    }
    return best === Infinity ? best : Math.max(0, best);
  }

  // c's box overlaps the player's with the player's centre ahead of c's: c drove (or was dropped) into it.
  function intoPlayer(c: TCar, car: CarSample) {
    const dx = car.x - c.x, dz = car.z - c.z;
    if (dx * dx + dz * dz > (c.halfL + PLAYER_HALF_L + 0.5) ** 2) return false;
    const fx = Math.sin(c.heading), fz = Math.cos(c.heading);
    if (dx * fx + dz * fz < 0) return false;
    for (const h of [c.heading, c.heading + Math.PI / 2, car.heading, car.heading + Math.PI / 2]) {
      const ax = Math.sin(h), az = Math.cos(h);
      const ext = (hh: number, hl: number, hw: number) => {
        const gx = Math.sin(hh), gz = Math.cos(hh);
        return Math.abs(gx * ax + gz * az) * hl + Math.abs(gz * ax - gx * az) * hw;
      };
      if (Math.abs(dx * ax + dz * az) > ext(c.heading, c.halfL, c.halfW) + ext(car.heading, PLAYER_HALF_L, PLAYER_HALF_W) + 0.05) return false;
    }
    return true;
  }

  // Who is within BACK_ROOM of c's rear bumper: −1 nobody, −2 the player, else that car.
  function behindWho(c: TCar, car: CarSample) {
    const fx = Math.sin(c.heading), fz = Math.cos(c.heading);
    const blocked = (dx: number, dz: number, hl: number, hw: number) => {
      const along = dx * fx + dz * fz;
      return along < 0 && along > -(c.halfL + hl + BACK_ROOM + room) && Math.abs(dx * fz - dz * fx) < c.halfW + hw + 0.2;
    };
    let room = 0;
    for (const o of cars) {
      room = o.speed; // one second of whatever is still rolling up behind
      if (o !== c && o.active && blocked(o.x - c.x, o.z - c.z, o.halfL, o.halfW)) return o.id;
    }
    room = 0;
    return blocked(car.x - c.x, car.z - c.z, PLAYER_HALF_L, PLAYER_HALF_W) ? -2 : -1;
  }

  // Distance along path p (c is at d0 on it) to where o's footprint comes within c's half width, minus c's half length.
  function pathGap(c: TCar, o: TCar, p: Path, d0: number) {
    const fx = Math.sin(o.heading);
    const fz = Math.cos(o.heading);
    for (let i = 0; i < p.cum.length; i++) {
      const d = p.cum[i] - d0;
      if (d < 0) continue;
      if (d > LOOK) break;
      const dx = p.pts[i * 3] - o.x;
      const dz = p.pts[i * 3 + 2] - o.z;
      const qa = Math.max(Math.abs(dx * fx + dz * fz) - o.halfL, 0);
      const ql = Math.max(Math.abs(dx * fz - dz * fx) - o.halfW, 0);
      if (qa * qa + ql * ql < (c.halfW + 0.05) ** 2) return d - c.halfL; // 8 m alleys: lanes 2 m apart
    }
    return Infinity;
  }

  // Half width a car takes up across its lane: more while it stands at an angle mid lane change (its tail sticks out).
  const wide = (c: TCar) => c.halfW + c.halfL * Math.abs(Math.sin(c.rel));

  // The chain of blockers ends at the player: a queue the player causes, not a deadlock.
  function waitsOnPlayer(c: TCar) {
    let k = c.blocker;
    for (let n = 0; n < cars.length && k >= 0 && cars[k] !== c; n++) k = cars[k].blocker;
    return k === -2;
  }

  function inCycle(c: TCar) {
    let k = c.blocker;
    for (let n = 0; n < cars.length && k >= 0; n++) {
      if (cars[k] === c) return true;
      k = cars[k].blocker;
    }
    return false;
  }

  // Free stretch of this edge at lateral `lat` (travel frame) from s − back to s + ahead, cars and player.
  function laneFree(c: TCar, lat: number, back: number, ahead: number, car: CarSample) {
    const e = edges[c.edge];
    for (const o of cars) {
      if (o === c || !o.active) continue;
      if (!o.path && o.edge === c.edge) {
        const os = o.dir === c.dir ? o.s : e.length - o.s;
        const ol = o.dir === c.dir ? o.lat : -o.lat;
        if (os > c.s - back && os < c.s + ahead && Math.abs(ol - lat) < 2.2 + wide(o) - o.halfW) return false;
      }
      // About to turn into this edge against us.
      // Turning into this edge against us within ~8 s.
      if (!o.path && o.next === c.edge && o.nextDir !== c.dir && e.length - c.s < ahead + 10) {
        if ((L.sEnd(edges[o.edge], o.dir) - o.s) / Math.max(o.speed, 3) < 8) return false;
      }
      if (o.path && (o.x - c.x) ** 2 + (o.z - c.z) ** 2 < 144) return false;
      if (o.path && o.next === c.edge && o.nextDir !== c.dir) return false;
    }
    const fx = Math.sin(c.heading);
    const fz = Math.cos(c.heading);
    const dx = car.x - c.x;
    const dz = car.z - c.z;
    const along = dx * fx + dz * fz;
    const right = -(dx * fz - dz * fx) + c.lat;
    return !(along > -back && along < ahead && Math.abs(right - lat) < 3);
  }

  // ---------- director ----------
  function approve(c: TCar, type: 'uturn' | 'park'): boolean {
    const d2 = dist2P(c.x, c.z);
    if (d2 < 15 * 15) return false;
    const along = (c.x - px) * pfx + (c.z - pz) * pfz;
    const side = Math.abs((c.x - px) * pfz - (c.z - pz) * pfx);
    if (along > 0 && along < Math.max(30, DIRECTOR_FRONT * pSpeed) && side < 15) return false;
    if (d2 > DIRECTOR_R * DIRECTOR_R && !c.visible) return true;
    if (time - director.near < DIRECTOR_GAP || time - director[type] < DIRECTOR_CD[type]) return false;
    director.near = time;
    director[type] = time;
    return true;
  }

  function logSpecial(c: TCar, type: 'uturn' | 'park' | 'curb') {
    stats.specials.push({ t: time, type, visible: c.visible });
  }

  function nextAttempt(c: TCar) {
    c.spT =
      c.persona === 'dolmus' ? rnd(rand, DOLMUS_EVERY)
      : c.persona === 'taxi' ? rnd(rand, TAXI_EVERY)
      : c.persona === 'parker' ? rnd(rand, PARK_EVERY)
      : Infinity;
  }

  function endSpecial(c: TCar) {
    c.special = 'none';
    c.phase = 0;
    c.latGoal = L.laneOff(edges[c.edge]);
    nextAttempt(c);
  }

  // The wide U-turn swings curb to curb: both curbs clear over its span (no parked cars, nobody stopped there).
  function uturnRoom(c: TCar, car: CarSample) {
    const e = edges[c.edge];
    const span = UTURN_RUN + e.width / 2 + 2;
    const sA = c.dir > 0 ? c.s : e.length - c.s;
    const right: 1 | -1 = c.dir > 0 ? -1 : 1;
    const curbs = (opt.curbFree?.(e.id, right, sA, sA + c.dir * span) ?? true) && (opt.curbFree?.(e.id, -right as 1 | -1, sA, sA + c.dir * span) ?? true);
    return curbs && laneFree(c, L.curbOff(e), 3, span, car) && laneFree(c, -L.curbOff(e), span, span, car);
  }

  // Starts a special if this car's turn has come and the spot allows it.
  function trySpecial(c: TCar, car: CarSample) {
    const e = edges[c.edge];
    const room = L.sEnd(e, c.dir) - c.s;
    if (c.persona === 'dolmus' || (c.persona === 'taxi' && rand() >= TAXI_UTURN_SHARE)) {
      const sA = c.dir > 0 ? c.s : e.length - c.s;
      const free = opt.curbFree?.(e.id, c.dir > 0 ? -1 : 1, sA, sA + c.dir * 14) ?? true;
      if (room > CURB_ROOM && free && c.s > L.sStart(e, c.dir) + 4 && laneFree(c, L.curbOff(e), 6, 20, car)) {
        c.special = 'curb';
        c.phase = 0;
        c.spT = TELEGRAPH;
        logSpecial(c, 'curb');
        return;
      }
    } else if (c.persona === 'taxi') {
      const ok = !e.oneWay && e.width >= UTURN_MIN_WIDTH && L.usable(e.id) && room > 15 && c.s > L.sStart(e, c.dir) + 12
        && laneFree(c, L.laneOff(e), 25, 2, car) && laneFree(c, -L.laneOff(e), 40, 40, car) && uturnRoom(c, car);
      if (ok && approve(c, 'uturn')) {
        c.special = 'uturn';
        c.phase = 0;
        c.spT = TELEGRAPH;
        logSpecial(c, 'uturn');
        return;
      }
    } else if (c.persona === 'parker') {
      if (room > 30 && c.s > L.sStart(e, c.dir) + 10 && laneFree(c, L.curbOff(e), 8, 10, car) && approve(c, 'park')) {
        c.special = 'park';
        c.phase = 0;
        c.spT = TELEGRAPH + 0.2;
        logSpecial(c, 'park');
        return;
      }
    }
    c.spT = 3; // try again a bit further on
  }

  // Runs the active special; returns a speed cap.
  function runSpecial(c: TCar, dt: number, car: CarSample): number {
    const e = edges[c.edge];
    c.spT -= dt;
    if (c.special === 'curb') {
      if (c.phase === 0) {
        c.blink = 2;
        if (c.spT <= 0) c.phase = 1;
        return 5;
      }
      if (c.phase === 1) {
        c.blink = 2;
        c.latGoal = L.curbOff(e);
        if (L.sEnd(e, c.dir) - c.s < 8) endSpecial(c); // ran out of street: give up
        else if (Math.abs(c.lat - c.latGoal) < 0.15 && (Math.abs(c.rel) < 0.02 || c.blockedT > 2)) {
          // In and straight (rolling until then): its tail must not stick out into the lane.
          if (c.speed < 0.1) {
            c.phase = 2;
            c.spT = rnd(rand, c.persona === 'dolmus' ? DOLMUS_STOP : TAXI_STOP);
          }
          return 0;
        }
        return Math.abs(c.lat - c.latGoal) < 0.6 ? 2 : 4;
      }
      if (c.phase === 2) {
        c.blink = c.persona === 'taxi' ? 3 : 2;
        if (c.spT <= 0) {
          c.phase = 3;
          c.spT = TELEGRAPH;
        }
        return 0;
      }
      if (c.phase === 3) {
        c.blink = 1;
        if (c.spT <= 0 && laneFree(c, L.laneOff(e), 30, 6, car)) {
          c.phase = 4;
          c.latGoal = L.laneOff(e);
        }
        return 0;
      }
      c.blink = 1;
      if (Math.abs(c.lat - c.latGoal) < 0.1) endSpecial(c);
      return 4;
    }
    if (c.special === 'park') {
      c.blink = 3;
      if (c.phase === 0) {
        if (c.spT <= 0 && c.speed < 0.1) {
          c.phase = 1;
          c.spT = rnd(rand, PARK_STOP);
        }
        return Math.max(0, c.spT) * 3; // eases to a stop over the telegraph
      }
      if (c.phase === 1) {
        if (c.spT <= 0) {
          c.phase = 2;
          c.spT = TELEGRAPH;
        }
        return 0;
      }
      c.blink = 1; // already in its lane: signal, then simply drive on
      if (c.spT <= 0) endSpecial(c);
      return 0;
    }
    // uturn
    if (c.phase === 0) {
      c.blink = 1;
      if (c.spT > 0) return 3;
      if (!laneFree(c, -L.laneOff(e), 35, 35, car) || !uturnRoom(c, car) || L.sEnd(e, c.dir) - c.s < 10) {
        endSpecial(c);
        return Infinity;
      }
      c.phase = 1;
      c.path = L.uturnPath(e, c.dir, c.s);
      c.pathD = 0;
      c.lat -= L.laneOff(e); // the path starts in the lane: keep any residual offset, steered out on it
      return 3;
    }
    c.blink = 1;
    return 3.5;
  }

  // ---------- spawning ----------
  function personaFor(c: TCar): Persona {
    if (c.kind === 'dolmus') return 'dolmus';
    if (c.kind === 'moto') return 'courier';
    if (opt.isTaxi(c.slot)) return 'taxi';
    const r = rand();
    if (r < AGGRESSIVE_SHARE) return 'aggressive';
    if (r < AGGRESSIVE_SHARE + PARKER_SHARE) return 'parker';
    if (live && (femaleDue || rand() < FEMALE_SHARE) && !cars.some((o) => o.active && o.persona === 'female')) {
      femaleDue = false;
      return 'female';
    }
    return 'normal';
  }

  function activate(c: TCar, edge: number, dir: 1 | -1, s: number) {
    const e = edges[edge];
    c.active = true;
    c.gen++;
    c.unseenT = 0;
    c.mode = 'drive';
    c.persona = personaFor(c);
    c.wed = -1;
    c.edge = edge;
    c.dir = dir;
    c.s = s;
    c.lat = c.latGoal = L.laneOff(e);
    c.rel = 0;
    c.path = null;
    c.pathNode = -1;
    c.committed = false;
    c.route.length = 0;
    c.ri = 0;
    const d = P(c);
    c.cruise = CLASS_SPEED[e.speed] * rnd(rand, d.speed);
    c.speed = c.prevSpeed = Math.min(c.cruise * 0.8, CLASS_SPEED[e.speed]);
    c.blink = 0;
    c.yielding = false;
    c.blocker = -1;
    c.waitT = c.lineT = c.holdT = c.ignoreAi = c.blockP = c.blockedT = c.backT = c.giveWayT = c.hitStop = c.nearPending = c.yellCd = c.hitYellCd = 0;
    c.ot = c.otT = c.knockT = c.recoverT = 0;
    c.hornCd = rand() * 3;
    c.special = 'none';
    c.phase = 0;
    nextAttempt(c);
    c.spT *= 0.3 + rand() * 0.7; // stagger the first attempt
    c.upright = true;
    planNext(c);
    place(c);
  }

  function deactivate(c: TCar) {
    release(c);
    c.active = false;
    c.path = null;
    c.mode = 'drive';
    c.y = -50;
    c.ghost = false;
    c.ramT = 0;
  }

  // A spot on a random lane in the ring [min, max] around the player; `view` set: out of view and heading in.
  function findSpot(c: TCar, min: number, max: number, view: TrafficView | null, tries: number) {
    for (let t = 0; t < tries; t++) {
      const ahead = jam && jamEdges.length > 0 && rand() < JAM_AHEAD;
      const e = edges[ahead ? jamEdges[Math.floor(rand() * jamEdges.length)] : Math.floor(rand() * edges.length)];
      if (!L.usable(e.id) || (!ahead && rand() * 1.3 > DISTRICT_W[e.district]) || (big(c) && e.speed === 'alley')) continue;
      const dir: 1 | -1 = e.oneWay || rand() < 0.5 ? 1 : -1;
      const s0 = L.sStart(e, dir) + 3, s1 = L.sEnd(e, dir) - 3;
      if (s1 <= s0) continue;
      const s = s0 + rand() * (s1 - s0);
      const q = L.lanePoint(e, dir, s, L.laneOff(e));
      const d2 = dist2P(q.x, q.z);
      if (d2 < min * min || d2 > max * max) continue;
      if (ahead && (px - q.x) * q.dx + (pz - q.z) * q.dz > 0 && rand() > JAM_ONCOMING) continue;
      if (view) {
        if (!ahead && t < tries * 0.75 && (px - q.x) * q.dx + (pz - q.z) * q.dz <= 0) continue; // mostly lanes heading in
        if (view.visible(q.x, q.y + 0.8, q.z, 4) && !(jam && view.covered?.(q.x, q.y, q.z))) continue;
      }
      const x = q.x, z = q.z;
      if (cars.some((o) => o.active && (o.x - x) ** 2 + (o.z - z) ** 2 < (jam ? JAM_CLEAR : SPAWN_CLEAR) ** 2)) continue;
      return { edge: e.id, dir, s };
    }
    return null;
  }

  // A stretch of lane out of view near the player, long enough for the whole convoy, and the cars to put on it.
  function spawnConvoy(view: TrafficView | null) {
    const members = cars
      .filter((c) => c.kind === 'car' && !opt.isTaxi(c.slot) && (!c.active || (c.wed < 0 && (!view || despawnable(c, STUCK_FAR)))))
      .sort((a, b) => Number(a.active) - Number(b.active))
      .slice(0, convoySize);
    if (members.length < convoySize) return false;
    for (let t = 0; t < 30; t++) {
      const e = edges[Math.floor(rand() * edges.length)];
      if (!L.usable(e.id) || e.speed === 'alley') continue;
      const dir: 1 | -1 = e.oneWay || rand() < 0.5 ? 1 : -1;
      const s1 = L.sEnd(e, dir) - 3 - rand() * 10;
      if (s1 - (convoySize - 1) * CONVOY_STEP < L.sStart(e, dir) + 3) continue;
      const fits = members.every((_, i) => {
        const q = L.lanePoint(e, dir, s1 - i * CONVOY_STEP, L.laneOff(e));
        const { x, y, z } = q;
        const d2 = dist2P(x, z);
        if (d2 < CONVOY_RING[0] ** 2 || d2 > CONVOY_RING[1] ** 2) return false;
        if (cars.some((o) => o.active && !members.includes(o) && hyp(o.x - x, o.z - z) < SPAWN_CLEAR / 2)) return false;
        return !view || !view.visible(x, y + 0.8, z, 4) || !!view.covered?.(x, y, z);
      });
      if (!fits) continue;
      members.forEach((c, i) => {
        if (c.active) deactivate(c);
        activate(c, e.id, dir, s1 - i * CONVOY_STEP);
        c.persona = 'wedding';
        c.wed = i;
        c.cruise = CLASS_SPEED[e.speed] * P(c).speed[0];
        c.speed = c.prevSpeed = c.cruise;
        c.spT = Infinity; // no curb stops
        c.route = i === 0 ? [] : [...members[0].route];
        c.ri = 0;
        planNext(c);
        stats.spawns++;
      });
      return true;
    }
    return false;
  }

  function updateConvoy(dt: number, view: TrafficView) {
    convoySeenT -= dt;
    const members = cars.filter((c) => c.active && c.persona === 'wedding');
    convoyT -= dt;
    // Crashed apart, or left far behind: a new one comes along.
    if (members.length < 2 && convoyT <= 0) {
      convoyT = CONVOY_RETRY;
      spawnConvoy(view);
      return;
    }
    convoyHornT -= dt;
    if (convoyHornT <= 0 && members.length) {
      convoyHornT = rnd(rand, CONVOY_HORN);
      const c = members[Math.floor(rand() * members.length)];
      honks.push({ x: c.x, z: c.z });
    }
    if (live && convoySeenT <= 0 && members.some((c) => c.visible && dist2P(c.x, c.z) < CONVOY_SEEN ** 2)) {
      convoySeenT = CONVOY_CD;
      events.push({ type: 'convoy' });
    }
  }

  function freeCar(): TCar | undefined {
    const free = cars.filter((c) => !c.active);
    return free[Math.floor(rand() * free.length)];
  }

  function fill(n: number) {
    for (let k = 0; k < n; k++) {
      const c = freeCar();
      const spot = c && (jam ? findSpot(c, JAM_SPAWN_MIN, JAM_BUBBLE, null, 60) : findSpot(c, RESET_MIN, BUBBLE, null, 60));
      if (!c || !spot) return;
      activate(c, spot.edge, spot.dir, spot.s);
      stats.resetFills++;
    }
  }

  function refill() {
    for (const c of cars) if (c.active) deactivate(c);
    jamEdges = jam ? streetsAhead(JAM_HOPS) : [];
    if (convoy) spawnConvoy(null);
    fill(target());
  }

  function population(dt: number, view: TrafficView) {
    const want = target();
    let n = cars.reduce((a, c) => a + (c.active && c.persona !== 'wedding' ? 1 : 0), 0);
    for (const c of cars) {
      if (!c.active) continue;
      const gone =
        despawnable(c, jam ? JAM_DESPAWN_R : DESPAWN_R)
        || (c.mode === 'wreck' && despawnable(c, WRECK_FAR))
        || (c.waitT > STUCK_T && despawnable(c, STUCK_FAR));
      if (gone) {
        deactivate(c);
        stats.despawns++;
        if (c.persona !== 'wedding') n--;
      }
    }
    if (n > want + 1) {
      let far: TCar | null = null;
      for (const c of cars) if (c.active && c.persona !== 'wedding' && despawnable(c, SURPLUS_R) && (!far || dist2P(c.x, c.z) > dist2P(far.x, far.z))) far = c;
      if (far) {
        deactivate(far);
        stats.despawns++;
      }
    }
    spawnT -= dt;
    if (n < want && spawnT <= 0) {
      spawnT = SPAWN_EVERY;
      const c = freeCar();
      const spot = c && (jam ? findSpot(c, JAM_SPAWN_MIN, JAM_BUBBLE, view, 24) : findSpot(c, SPAWN_MIN, BUBBLE, view, 12));
      if (c && spot) {
        activate(c, spot.edge, spot.dir, spot.s);
        stats.spawns++;
      }
    }
  }

  // ---------- knocks ----------
  function loosen(c: TCar) {
    release(c);
    c.path = null;
    c.special = 'none';
    c.ot = 0;
    c.mode = 'knocked';
    if (c.persona === 'wedding') c.persona = 'normal'; // out of the convoy
    c.knockT = KNOCK_T;
    c.kvx = Math.sin(c.heading) * c.speed;
    c.kvz = Math.cos(c.heading) * c.speed;
    c.kvy = 0;
    c.struck = false;
    c.flung = false;
    c.flungY = -Infinity;
    c.kspin = c.kwx = c.kwz = 0;
    c.vx = c.kvx;
    c.vz = c.kvz;
  }

  // Will the player's box (three circles along it) touch c's within PRE_T, closing fast?
  let preChecks = 0;
  function aboutToHit(c: TCar, car: CarSample) {
    const dx = car.x - c.x;
    const dz = car.z - c.z;
    const d2 = dx * dx + dz * dz;
    if (d2 > PRE_RANGE * PRE_RANGE) return false;
    const fx = Math.sin(c.heading), fz = Math.cos(c.heading);
    const rvx = car.vx - fx * c.speed, rvz = car.vz - fz * c.speed;
    if (-(rvx * dx + rvz * dz) / (Math.sqrt(d2) || 1) < PRE_CLOSING || preChecks++ >= PRE_MAX) return false;
    const px = Math.sin(car.heading), pz = Math.cos(car.heading);
    for (const t of PRE_T) {
      for (const k of [-1.3, 0, 1.3]) {
        const qx = dx + rvx * t + px * k;
        const qz = dz + rvz * t + pz * k;
        const qa = Math.max(Math.abs(qx * fx + qz * fz) - c.halfL, 0);
        const ql = Math.max(Math.abs(qx * fz - qz * fx) - c.halfW, 0);
        if (qa * qa + ql * ql < (PLAYER_HALF_W + 0.1) ** 2) return true;
      }
    }
    return false;
  }

  function knock(c: TCar, car: CarSample) {
    loosen(c);
    // Push away from the player, roughly the share of the impact a ~900 kg car takes from a 1200 kg one.
    const dx = c.x - car.x, dz = c.z - car.z;
    const l = hyp(dx, dz) || 1;
    const push = car.impact * 0.8;
    c.kvx = Math.sin(c.heading) * c.speed + (dx / l) * push;
    c.kvz = Math.cos(c.heading) * c.speed + (dz / l) * push;
    // Off-centre hits spin it: the player's velocity crossed with the offset.
    c.kspin = Math.max(-3, Math.min(3, ((dx * car.vz - dz * car.vx) / l) * 0.12));
    c.kvy = KNOCK_LIFT;
    c.struck = true;
    stats.knocks++;
  }

  // Did the player's last impact come from c?
  function touched(c: TCar, car: CarSample, dt: number) {
    const [ax, az, bx, bz, cx, cz] = speeds;
    const pushes = [[ax - bx, az - bz], [bx - cx, bz - cz]].filter(([x, z]) => hyp(x, z) > car.impact / 2);
    const { x: wide, z: long } = activeVehicle().spec.scale;
    const dx = car.x - c.x, dz = car.z - c.z;
    const near = RAM_TOUCH + car.impact * (RAM_PARTED + dt);
    let gap = -Infinity;
    const sides: [number, number][] = [];
    for (const h of [c.heading, c.heading + Math.PI / 2, car.heading, car.heading + Math.PI / 2]) {
      const nx = Math.sin(h), nz = Math.cos(h);
      const ext = (hh: number, hl: number, hw: number) => {
        const gx = Math.sin(hh), gz = Math.cos(hh);
        return Math.abs(gx * nx + gz * nz) * hl + Math.abs(gz * nx - gx * nz) * hw;
      };
      const at = dx * nx + dz * nz;
      const apart = Math.abs(at) - ext(c.heading, c.halfL, c.halfW) - ext(car.heading, PLAYER_HALF_L * long, PLAYER_HALF_W * wide);
      if (apart > near) return false;
      gap = Math.max(gap, apart);
      sides.push([apart, Math.max(...pushes.map(([x, z]) => ((x * nx + z * nz) / hyp(x, z)) * (at < 0 ? -1 : 1)))]);
    }
    return sides.some(([apart, pushed]) => apart > gap - RAM_CORNER && pushed > RAM_PUSHED);
  }

  // s until c's box and the player's meet, both going on as they do (0 = they do already), and how fast they close in on the
  // side that meets. Infinity: they pass each other.
  function meets(c: TCar, car: CarSample): { t: number; closing: number } {
    const loose = c.mode !== 'drive';
    const rx = car.vx - (loose ? c.vx : Math.sin(c.heading) * c.speed), rz = car.vz - (loose ? c.vz : Math.cos(c.heading) * c.speed);
    const { x: wide, z: long } = activeVehicle().spec.scale;
    const dx = car.x - c.x, dz = car.z - c.z;
    let from = -Infinity, to = Infinity, closing = 0;
    for (const h of [c.heading, c.heading + Math.PI / 2, car.heading, car.heading + Math.PI / 2]) {
      const nx = Math.sin(h), nz = Math.cos(h);
      const ext = (hh: number, hl: number, hw: number) => {
        const gx = Math.sin(hh), gz = Math.cos(hh);
        return Math.abs(gx * nx + gz * nz) * hl + Math.abs(gz * nx - gx * nz) * hw;
      };
      const at = dx * nx + dz * nz;
      const going = rx * nx + rz * nz;
      const reach = ext(c.heading, c.halfL, c.halfW) + ext(car.heading, PLAYER_HALF_L * long, PLAYER_HALF_W * wide);
      if (Math.abs(going) < 0.01) {
        if (Math.abs(at) >= reach) return { t: Infinity, closing: 0 };
        continue;
      }
      const t = (-Math.sign(going) * reach - at) / going;
      if (t > from) [from, closing] = [t, Math.abs(going)];
      to = Math.min(to, (Math.sign(going) * reach - at) / going);
    }
    return from < to && to > 0 ? { t: Math.max(from, 0), closing } : { t: Infinity, closing: 0 };
  }

  let owed = 0; // s the impact of a plough() may still take to come back as car.impact
  function plough(c: TCar, dt: number, car: CarSample, view: TrafficView) {
    c.ramT = Math.max(0, c.ramT - dt);
    const reach = c.halfL + PLAYER_HALF_L + 2 + (car.speed + 25) * (RAM_AHEAD + dt);
    const { t, closing } = dist2P(c.x, c.z) < reach * reach ? meets(c, car) : { t: Infinity, closing: 0 };
    if (c.ramT > 0) return;
    const low = c.y - (car.y ?? c.y) < RAM_LEVEL;
    const hits = low && car.speed > RAM_FAST && closing > RAM_CLOSING;
    // Under or in it right after the throw: solid again only once they are apart.
    c.ghost = (hits && t < RAM_AHEAD + dt) || (c.ghost && t === 0);
    if (hits && t <= dt / 2) hurl(c, car, closing, view);
  }

  function hurl(c: TCar, car: CarSample, closing: number, view: TrafficView) {
    const kind = RAM_KIND[c.kind];
    const v = hyp(car.vx, car.vz) || 1;
    const hard = clamp((v - RAM_FAST) / (RAM_FULL - RAM_FAST), 0, 1);
    const of = ([a, b]: number[], k = hard) => a + (b - a) * k;
    const fx = car.vx / v, fz = car.vz / v; // the player's way, and the left of it
    const lx = fz, lz = -fx;
    const off = (c.x - car.x) * lx + (c.z - car.z) * lz;
    const on = of(RAM_ON) * kind.throw, out = of(RAM_SIDE) * kind.throw;
    // To the side it already is on, unless the other one has more room; rather over the road than over the pavement.
    const pos = graph.locate(c.x, c.z);
    const mid = pos.kind === 'edge' ? graph.sample(pos.edge, pos.t, 0) : null;
    const toMid = mid ? (mid.x - c.x) * lx + (mid.z - c.z) * lz : 0;
    const free = (side: 1 | -1) => {
      const wx = fx * on + lx * out * side, wz = fz * on + lz * out * side;
      const l = hyp(wx, wz);
      const way = view.room?.(c.x, c.y, c.z, wx / l, wz / l, RAM_ROOM) ?? RAM_ROOM;
      const beside = view.room?.(c.x, c.y, c.z, lx * side, lz * side, RAM_ROOM / 2) ?? RAM_ROOM / 2;
      return way / RAM_ROOM + beside / (RAM_ROOM / 2) + side * (0.5 * clamp(off / c.halfW, -1, 1) + 0.4 * clamp(toMid, -1, 1));
    };
    const side = free(1) >= free(-1) ? 1 : -1;
    if (c.mode === 'drive') loosen(c);
    c.mode = 'knocked';
    c.kvx = fx * on + lx * out * side;
    c.kvz = fz * on + lz * out * side;
    c.kvy = of(RAM_UP, Math.sqrt(hard)) * kind.throw;
    // Mostly over its own long side: over its length it would scrape along the road.
    const along = Math.abs(Math.sin(c.heading) * fx + Math.cos(c.heading) * fz);
    const over = of(RAM_ROLL) * kind.spin, end = of(RAM_DIVE) * kind.spin;
    const roll = (end + (over - end) * along) * side, dive = over + (end - over) * along;
    c.kwx = lz * roll + fz * dive;
    c.kwz = -lx * roll - fx * dive;
    c.kspin = of(RAM_YAW) * kind.spin * (off < 0 ? -1 : 1);
    c.knockT = KNOCK_T;
    c.struck = c.flung = c.ghost = true;
    c.flungY = c.y;
    c.ramT = RAM_AGAIN;
    c.hitStop = HIT_STOP;
    c.nearPending = 0;
    honks.push({ x: c.x, z: c.z });
    yell(c, 'hit');
    const [per, least, most] = RAM_IMPACT;
    events.push({ type: 'ram', keep: of(kind.keep, clamp(closing / RAM_CLOSED, 0, 1)), impact: clamp(closing * per, least, most) });
    owed = 0.2;
    stats.knocks++;
  }

  function fling(c: TCar, car: CarSample) {
    if (c.mode === 'drive') loosen(c); // else its kv* are still those it had before this hit, or the last one's
    const hard = Math.min(1, car.impact / RAM_HARD);
    const dx = c.x - car.x, dz = c.z - car.z;
    const l = hyp(dx, dz) || 1;
    // Half away from the player, half the way the player drives: a car hit on a corner flies on, not into the shop beside it.
    const v = hyp(car.vx, car.vz) || 1;
    const ax = dx / l + car.vx / v, az = dz / l + car.vz / v;
    const al = hyp(ax, az) || 1;
    // What it still had towards the player is gone, and it is not solid for the player until they are apart: a second hit
    // would shove the player back.
    const own = c.struck ? 0 : 1;
    const push = car.impact * RAM_PUSH - Math.min(0, own * (c.kvx * ax + c.kvz * az) / al);
    c.kvx = own * c.kvx + (ax / al) * push;
    c.kvz = own * c.kvz + (az / al) * push;
    c.ghost = true;
    c.ramT = RAM_AGAIN;
    const over = hyp(c.kvx, c.kvz) / RAM_SPEED_MAX;
    if (over > 1) {
      c.kvx /= over;
      c.kvz /= over;
    }
    c.kvy = RAM_LIFT[0] + (RAM_LIFT[1] - RAM_LIFT[0]) * hard;
    const turn = (dx * car.vz - dz * car.vx) / l;
    c.kspin = (turn < 0 ? -1 : 1) * (RAM_SPIN[0] + (RAM_SPIN[1] - RAM_SPIN[0]) * hard);
    c.knockT = KNOCK_T;
    c.struck = c.flung = true;
    c.flungY = c.y;
    stats.knocks++;
  }

  // After a knock: back into traffic if upright and on the road, otherwise a hazard-lit wreck (rule 1 clears it).
  function settle(c: TCar) {
    c.mode = 'wreck';
    c.blink = 3;
    const pos = graph.locate(c.x, c.z);
    if (!c.upright || pos.kind === 'off') return;
    let node = pos.kind === 'node' ? pos.node : -1;
    // Its street (or, inside a junction disc, any street there): straight back into the lane where it stands.
    const cands = pos.kind === 'edge' ? [pos.edge] : nodes[pos.node].edges;
    for (const id of cands) {
      if (!L.usable(id)) continue;
      const e = edges[id];
      const pr = L.project(e, c.x, c.z);
      for (const dir of [1, -1] as const) {
        if (dir < 0 && e.oneWay) continue;
        const s = dir > 0 ? pr.sA : e.length - pr.sA;
        const lat = dir > 0 ? -pr.left : pr.left;
        const q = L.lanePoint(e, dir, s, 0);
        const off = wrap(c.heading - Math.atan2(q.dx, q.dz));
        if (Math.abs(off) > 1.3 || Math.abs(lat) > e.width / 2 + 0.3) continue;
        if (s < L.sStart(e, dir) || s > L.sEnd(e, dir)) {
          if (pos.kind === 'edge') node = s < L.sStart(e, dir) ? L.startNode(e, dir) : L.endNode(e, dir);
          continue;
        }
        c.edge = e.id;
        c.dir = dir;
        c.s = s;
        c.lat = lat;
        c.rel = -off; // steers back into the lane as it drives off
        c.route.length = 0;
        c.ri = 0;
        return recover(c);
      }
    }
    if (node < 0) return;
    // In or at a junction: a short path onto the best-aligned lane leaving it.
    let best = -1;
    let bestOff = 1.3;
    // Never hit: it still knows where it was going.
    if (!c.struck && nodes[node].edges.includes(c.next) && L.usable(c.next) && L.legal(c.next, node) && c.next !== c.edge) best = c.next;
    else for (const id of nodes[node].edges) {
      if (!L.usable(id) || !L.legal(id, node)) continue;
      const e = edges[id];
      const q = L.lanePoint(e, e.a === node ? 1 : -1, L.sStart(e, e.a === node ? 1 : -1), L.laneOff(e));
      if (hyp(q.x - c.x, q.z - c.z) < 3) continue;
      const off = Math.abs(wrap(c.heading - Math.atan2(q.x - c.x, q.z - c.z)));
      if (off < bestOff) [best, bestOff] = [id, off];
    }
    if (best < 0) return;
    const e = edges[best];
    const dir: 1 | -1 = e.a === node ? 1 : -1;
    c.path = L.rejoinPath(c.x, c.y, c.z, c.heading, e, dir);
    c.pathD = 0;
    c.pathNode = node; // claimed once the recovery pause is over
    c.edge = c.next = best;
    c.dir = c.nextDir = dir;
    c.lat = c.rel = 0; // the path starts at its pose, along its heading
    c.route.length = 0;
    c.ri = -1; // leavePath steps it to 0: a fresh route from the lane's end
    recover(c);
  }

  function recover(c: TCar) {
    c.mode = 'drive';
    c.latGoal = L.laneOff(edges[c.edge]);
    // Never hit (went dynamic for a predicted crash that didn't come): just carry on.
    if (c.struck) c.speed = 0;
    c.recoverT = c.struck ? RECOVER_T : 0.01; // a tick, so a junction rejoin still gets claimed
    c.special = 'none';
    c.ot = 0;
    nextAttempt(c);
    if (!c.path) planNext(c);
    stats.recovered++;
  }

  function yell(c: TCar, topic: DriverYell['topic']) {
    if (!yells || (topic === 'hit' ? c.hitYellCd : c.yellCd) > 0) return;
    c.yellCd = YELL_CD;
    if (topic === 'hit') c.hitYellCd = YELL_CD;
    yells.push({ topic, vehicle: c.kind === 'car' && c.persona === 'taxi' ? 'taxi' : c.kind, seed: c.id * 31 + c.gen, x: c.x, z: c.z, female: c.persona === 'female' });
  }

  // ---------- one car ----------
  // m from the player's centre to car c's box
  function boxGap(c: TCar, car: CarSample) {
    const fx = Math.sin(c.heading);
    const fz = Math.cos(c.heading);
    const dx = car.x - c.x;
    const dz = car.z - c.z;
    return hyp(Math.max(Math.abs(dx * fx + dz * fz) - c.halfL, 0), Math.max(Math.abs(dx * fz - dz * fx) - c.halfW, 0));
  }
  function contact(c: TCar, dt: number, car: CarSample) {
    const gap = boxGap(c, car);
    if (c.id === hitId && c.hitStop <= 0) {
      events.push({ type: 'trafficHit', impact: car.impact });
      c.hitStop = HIT_STOP;
      c.nearPending = 0;
      honks.push({ x: c.x, z: c.z });
      yell(c, 'hit');
      if (car.ram) fling(c, car);
      else if (car.impact >= KNOCK_IMPACT && c.mode === 'drive') knock(c, car);
      c.struck = true;
    }
    if (c.nearPending > 0) {
      c.nearPending -= dt;
      if (c.nearPending <= 0) {
        c.nearCd = NEAR_COOLDOWN;
        if (live) {
          events.push({ type: 'nearMiss', target: 'car' });
          yell(c, 'near');
        }
      }
    } else if (live && c.nearCd <= 0 && c.hitStop <= 0 && car.speed > NEAR_SPEED) {
      const clearance = gap - PLAYER_HALF_W;
      if (clearance > 0.05 && clearance < NEAR_GAP) c.nearPending = NEAR_CONFIRM;
    }
  }

  function step(c: TCar, dt: number, car: CarSample) {
    c.hitStop = Math.max(0, c.hitStop - dt);
    c.nearCd = Math.max(0, c.nearCd - dt);
    c.yellCd = Math.max(0, c.yellCd - dt);
    c.hitYellCd = Math.max(0, c.hitYellCd - dt);
    contact(c, dt, car);
    if (live && c.mode === 'drive' && aboutToHit(c, car)) {
      loosen(c);
      stats.preKnocks++;
    }
    if (c.mode !== 'drive') {
      c.blocker = -1;
      if (c.y < c.flungY - RAM_FELL) return deactivate(c);
    }
    if (c.mode === 'knocked') {
      c.knockT -= dt;
      c.blink = 0;
      c.braking = false;
      if ((c.knockT <= 0 && c.speed < 1.2) || c.knockT < -4 || (!c.struck && c.knockT < KNOCK_T - LOOSE_T)) {
        settle(c);
        if ((c.mode as Mode) === 'wreck') {
          stats.wrecks++;
          if (!c.struck) stats.wrecksUnhit++;
        }
        c.knockT = 0;
      }
      return;
    }
    if (c.mode === 'wreck') {
      c.blink = 3;
      c.braking = false;
      // The player may have shoved it back onto the road.
      c.knockT -= dt;
      if (c.knockT < -WRECK_RETRY && c.upright) {
        c.knockT = 0;
        settle(c);
      }
      return;
    }
    const d = P(c);
    const e = edges[c.edge];
    c.ignoreAi = Math.max(0, c.ignoreAi - dt);
    c.hornCd = Math.max(0, c.hornCd - dt);
    c.blink = 0;

    // ---- obstacles ----
    const sc = scan(c, car);
    const gap = sc.gap;
    c.blocker = sc.who;
    const stopped = c.speed < 0.3;
    if (sc.who !== -1 && stopped) c.blockedT += dt;
    else c.blockedT = 0;
    c.blockP = sc.who === -2 && gap < 4 ? c.blockP + dt : 0;
    if (c.blockedT > d.honkAfter && c.hornCd <= 0) {
      if (rand() < d.honkChance) honks.push({ x: c.x, z: c.z });
      c.hornCd = d.honkCd;
    }
    if (c.blockP > STANDOFF && c.backT <= 0 && !c.path && c.s > L.sStart(e, c.dir) + 1 && laneFree(c, c.lat, 8, -c.halfL, car)) {
      c.backT = BACK_TIME;
      c.blockP = 0;
    }
    // Inside a standing player (it parked or was dropped onto this car's nose): back off at once.
    if (c.backT <= 0) c.intoP = false;
    if (c.backT <= 0 && pSpeed < PLAYER_STILL && intoPlayer(c, car)) {
      c.backT = BACK_TIME;
      c.blockP = 0;
      c.intoP = true;
    }

    // ---- target speed ----
    let v = jam && c.kind !== 'moto' ? c.cruise * JAM_PACE : c.cruise;
    if (c.recoverT > 0) {
      c.recoverT -= dt;
      c.blink = 1;
      v = 0;
      // Rejoining through a junction it already stands in: claim it, so nobody else starts across.
      if (c.recoverT <= 0 && c.path && c.pathNode >= 0 && !c.committed) {
        // Wait for the ring, unless the ring is waiting for us (we stand in its way).
        const k = L.roundabout[c.pathNode] ? ringBusy(c, c.pathNode, c.path, RING_GAP) : -1;
        if (k >= 0 && cars[k].speed > 0.2) {
          c.recoverT = 0.2;
          c.blocker = k;
        } else claim(c, c.pathNode);
      }
    }
    if (c.path) {
      const ring = c.pathNode >= 0 && L.roundabout[c.pathNode];
      v = Math.min(v, ring ? RING_SPEED : Infinity, curveSpeed(c, c.path, c.pathD));
      // Still on the entry curve: hold short of the ring while someone comes round.
      const merge = c.path.cum[c.path.raw1];
      if (ring && c.pathD < merge - c.halfL - RING_HOLD + 0.5 && ringBusy(c, c.pathNode, c.path, ringGap(c)) >= 0) {
        v = Math.min(v, Math.sqrt(2 * SOFT_DECEL * Math.max(0, merge - c.pathD - c.halfL - RING_HOLD)));
      }
    } else {
      const dEnd = L.sEnd(e, c.dir) - c.s;
      if (dEnd < BLINK_AHEAD && c.special === 'none' && c.ot === 0 && c.next !== c.edge) {
        const side = L.turnSide(e, c.dir, c.next);
        if (side) c.blink = side < 0 ? 1 : 2;
      }
      if (c.nextPath) v = Math.min(v, curveSpeed(c, c.nextPath, -dEnd));
      if (L.roundabout[L.endNode(e, c.dir)]) v = Math.min(v, Math.sqrt(RING_SPEED ** 2 + 2 * APPROACH_DECEL * dEnd));
      if (!c.committed) {
        const commitAt = Math.max(5, (c.speed * c.speed) / (2 * SOFT_DECEL) + 3);
        if (dEnd < commitAt && c.special === 'none' && c.ot === 0 && !tryCommit(c)) {
          if (stopped && dEnd < c.halfL + 3) c.lineT += dt;
        }
        // Waiting cars stop with the front bumper at the curb line, clear of the junction paths.
        // In a narrow two-way street turning cars cut close: wait further back.
        const hold = L.laneOff(e) < 1.5 && !e.oneWay ? -1.5 : 0.7;
        if (!c.committed) v = Math.min(v, Math.sqrt(2 * SOFT_DECEL * Math.max(0, dEnd - c.halfL + hold)));
        // ...and well back from the mouth while someone is already turning in.
        if (!c.committed && !e.oneWay && e.width < NARROW && dEnd > NARROW_CLEAR - c.halfL) {
          const o = cars.find((o) => o.active && o !== c && (o.path || o.committed) && o.next === c.edge && o.nextDir !== c.dir && o.speed > 0.2);
          if (o) {
            v = Math.min(v, Math.sqrt(2 * SOFT_DECEL * Math.max(0, dEnd - NARROW_CLEAR - c.halfL)));
            if (c.blocker === -1) c.blocker = o.id;
          }
        }
      } else {
        c.lineT = 0;
        c.holdT = stopped ? c.holdT + dt : 0;
        if (c.holdT > COMMIT_HOLD) release(c); // stuck short of the junction: let the others through
      }
      // Specials and overtaking happen mid-block only.
      if (c.special === 'none' && c.ot === 0 && c.recoverT <= 0) {
        c.spT -= dt;
        if (c.spT <= 0 && !c.committed) trySpecial(c, car);
      }
      if (c.special !== 'none') v = Math.min(v, runSpecial(c, dt, car));
      v = Math.min(v, c.kind === 'moto' ? filterPast(c, dt, car) : overtake(c, dt, car));
      if (c.ot === 0 && c.special === 'none') c.latGoal = L.laneOff(e);
    }
    if (c.special === 'uturn' && c.path) v = Math.min(v, runSpecial(c, dt, car));
    if (gap < LOOK) v = Math.min(v, Math.max(0, gap - d.minGap) / d.headway);
    if (gap < d.minGap * 0.6) v = 0;
    const yv = yieldSpeed(c);
    c.yielding = yv < v || c.blocker === -3; // −3: held at the line by a crossing past the junction
    if (c.yielding && c.blocker === -1 && yv < 0.5) c.blocker = -3;
    v = Math.min(v, yv);
    if (c.hitStop > 0) v = 0;
    if (c.giveWayT > 0 && c.backT <= 0) {
      c.giveWayT -= dt;
      v = 0;
    }

    c.prevSpeed = c.speed;
    if (c.speed < v) c.speed = Math.min(v, c.speed + d.accel * dt);
    else c.speed = Math.max(v, c.speed - (v < c.speed - 2 || gap < d.minGap * 1.5 ? HARD_DECEL : SOFT_DECEL) * dt);
    c.braking = c.speed < c.prevSpeed - 0.8 * dt || (c.speed < 0.2 && c.active);
    // Cut off by the player: braking harder than SOFT_DECEL allows.
    if (live && c.blocker === -2 && gap < CUT_GAP && pSpeed > PLAYER_STILL && c.prevSpeed > CUT_SPEED && c.prevSpeed - c.speed > SOFT_DECEL * 1.2 * dt)
      yell(c, 'near');

    // ---- deadlock breaker ----
    const byChoice = c.special !== 'none' || c.yielding || c.hitStop > 0 || c.recoverT > 0 || c.giveWayT > 0 || waitsOnPlayer(c);
    c.waitT = stopped && !byChoice ? c.waitT + dt : 0;
    if (c.waitT > DEADLOCK_T && c.blocker >= 0 && inCycle(c)) breakDeadlock(c, car);
    else if (c.path && c.committed && c.waitT > BOX_STUCK_T && c.blocker >= 0 && !c.visible && cars[c.blocker].visible === false) {
      c.ignoreAi = GHOST_T;
      c.waitT = 0;
      stats.ghosts++;
      stats.boxStuck++;
    }

    // ---- steer, then move ----
    const ds = c.backT > 0 ? 0 : c.speed * dt;
    let fwd = ds;
    if (ds > 0 || c.rel !== 0) {
      const err = (c.path ? 0 : c.latGoal) - c.lat;
      // Steering shares the curvature budget with the path's own bend there (a floor keeps it converging).
      let kPath = 0;
      if (c.path) {
        let i = 0;
        while (i < c.path.cum.length - 1 && c.path.cum[i] < c.pathD) i++;
        kPath = c.path.curv[i];
      }
      const kap = Math.max(0.03, Math.min(KAPPA, d.aLat / Math.max(c.speed * c.speed, 1e-3)) - kPath);
      const k = Math.min(Math.max(c.speed - 2, 0) / 10, 1);
      const relMax = REL_MAX[0] + (REL_MAX[1] - REL_MAX[0]) * k;
      // Aim at the angle it can still straighten out from by the goal (like braking: rel² ≈ 2 κ |err|).
      const want = Math.sign(err) * Math.min(relMax, 0.9 * Math.sqrt(2 * kap * Math.abs(err)));
      c.rel += Math.max(-kap * ds, Math.min(kap * ds, want - c.rel));
      c.lat += ds * Math.sin(c.rel);
      fwd = ds * Math.cos(c.rel);
      if (Math.abs(err) < 0.01 && Math.abs(c.rel) < 0.01) {
        c.lat += err;
        if (Math.abs(c.rel) < kap * ds) c.rel = 0; // only as fast as it could steer (no snap at walking pace)
      }
    }
    if (c.backT > 0) {
      c.backT -= dt;
      c.speed = 0;
      const w = behindWho(c, car);
      if (w >= 0) {
        // Boxed in while backing out of the player: the car behind makes room too (it chains down the queue).
        const o = cars[w];
        if (c.intoP && o.mode === 'drive' && o.backT <= 0 && o.speed < 0.5) {
          o.backT = BACK_TIME;
          o.intoP = true;
        } else if (!c.intoP) c.backT = 0;
      } else if (w === -2) c.backT = 0;
      else {
        const back = (c.intoP ? BACK_OUT_SPEED : BACK_SPEED) * dt;
        if (c.path) c.pathD = Math.max(0, c.pathD - back);
        else c.s = Math.max(c.intoP ? c.halfL : L.sStart(e, c.dir), c.s - back); // out of the player: into the box if need be
      } // out of the player: a little into the box if need be
    } else if (c.path) {
      c.pathD += fwd;
      if (c.pathD >= c.path.len) leavePath(c);
    } else {
      const end = L.sEnd(e, c.dir);
      const s = c.s + fwd;
      if (s >= end && c.committed && c.nextPath) {
        c.path = c.nextPath;
        c.pathD = s - end;
        c.lat -= L.laneOff(e); // path-relative from here: a residual offset is steered out on the path
        c.latGoal = 0;
      } else c.s = s >= end ? Math.max(c.s, end) : s;
    }
    place(c);
  }

  // Speed cap from the curvature of path p from distance d on it (d < 0: still that far before it), braking into
  // tighter bits ahead at APPROACH_DECEL.
  function curveSpeed(c: TCar, p: Path, d: number) {
    const a = P(c).aLat;
    let v = Infinity;
    for (let i = 0; i < p.curv.length; i++) {
      const ahead = p.cum[i] - d;
      if (ahead < -1) continue;
      if (ahead > 40) break;
      if (p.curv[i] > 1e-3) v = Math.min(v, Math.sqrt(a / p.curv[i] + 2 * APPROACH_DECEL * Math.max(0, ahead)));
    }
    return v;
  }

  // Speed cap for the crossings announced through setYields(): stop YIELD_GAP short of the band, unless already
  // too close to stop without a hard brake (then it goes through: pedestrians read `yielding` and wait).
  function yieldSpeed(c: TCar): number {
    let v = Infinity;
    for (const y of yields) {
      let d: number; // front bumper to the near edge of the band
      let left: number; // c's (or its exit lane's) lateral, m left of a→b
      if (!c.path && y.edge === c.edge) {
        d = (c.dir > 0 ? y.s : edges[c.edge].length - y.s) - y.halfWidth - c.s - c.halfL;
        left = c.dir > 0 ? -c.lat : c.lat;
      } else if (y.edge === c.next && c.special !== 'uturn' && (c.path || c.nextPath)) {
        const ne = edges[c.next];
        const into = (c.nextDir > 0 ? y.s : ne.length - y.s) - L.sStart(ne, c.nextDir);
        const before = c.path ? c.path.len - c.pathD : L.sEnd(edges[c.edge], c.dir) - c.s + c.nextPath!.len;
        d = before + into - y.halfWidth - c.halfL;
        left = c.nextDir > 0 ? -L.laneOff(ne) : L.laneOff(ne);
      } else continue;
      if (d > LOOK || d < -c.halfL * 2) continue;
      // Someone in or next to c's lane: c stops short of the band (front bumper ≥ YIELD_GAP before it) and doesn't
      // creep. Too late for that (a late or running claim, nose already in the band): it never parks on the spot —
      // it clears the band, unless the person is right in front of it (then it brakes as hard as it can).
      const near = y.lat === undefined || Math.abs(y.lat - left) < c.halfW + YIELD_LANE;
      const direct = y.lat === undefined || Math.abs(y.lat - left) < c.halfW + 0.5;
      const canStop = d >= 0 && c.speed * c.speed <= 2 * HARD_DECEL * Math.max(d - 0.3, 0);
      if (near && (canStop || (c.yielding && d >= 0 && c.speed < 1))) v = Math.min(v, Math.sqrt(2 * SOFT_DECEL * Math.max(0, d - YIELD_GAP)));
      else if (direct) v = 0;
    }
    return v;
  }

  function leavePath(c: TCar) {
    const over = c.pathD - c.path!.len;
    if (c.special === 'uturn') {
      c.dir = -c.dir as 1 | -1;
      c.s = c.path!.endS + over;
      c.path = null;
      endSpecial(c);
      c.lat += c.latGoal;
      c.route.length = 0;
      c.ri = 0;
      planNext(c);
      return;
    }
    const endS = c.path!.key === 'rejoin' ? c.path!.endS : -1;
    release(c);
    c.path = null;
    c.edge = c.next;
    c.dir = c.nextDir;
    c.ri++;
    const e = edges[c.edge];
    c.s = (endS >= 0 ? endS : L.sStart(e, c.dir)) + over;
    c.latGoal = L.laneOff(e);
    c.lat += c.latGoal;
    c.cruise = CLASS_SPEED[e.speed] * rnd(rand, P(c).speed);
    planNext(c);
  }

  // Around a stopped car (double parker, wreck) when the other lane is clear; returns a speed cap.
  function overtake(c: TCar, dt: number, car: CarSample): number {
    const e = edges[c.edge];
    const otLat = -L.laneOff(e);
    const canLane = !e.oneWay || e.lanes === 2;
    if (c.ot === 0) {
      const o = c.blocker >= 0 ? cars[c.blocker] : null;
      const player = c.blocker === -2 && pSpeed < PLAYER_STILL && c.blockedT > PLAYER_ROUND_T;
      if ((!o && !player) || !canLane || c.special !== 'none' || c.committed) return Infinity;
      const parker = o !== null && o.special === 'park' && o.phase >= 1 && o.edge === c.edge && o.dir === c.dir && !o.path;
      if (o && !parker && o.mode === 'drive') return Infinity;
      // A knocked car's lane fields are stale: place it by distance ahead (the player: its long side, worst case).
      const oh = o ? o.halfL : PLAYER_HALF_L;
      const os = c.s + scanOut.gap + c.halfL + oh;
      const past = os + oh + c.halfL + OT_BACK_GAP;
      if (past > L.sEnd(e, c.dir) - 2 || scanOut.gap > 12) return Infinity;
      c.ot = 1;
      c.otT = OT_SIGNAL;
      c.otPast = past;
      c.otStart = os - oh - c.halfL;
    }
    if (c.ot === 1) {
      // The obstacle went away (the player drove off, the parker left): forget it.
      const w = scanOut.who;
      if (w === -1 || scanOut.gap > SPLIT_START + 2 || (w === -2 && pSpeed > PLAYER_STILL) || (w >= 0 && cars[w].mode === 'drive' && cars[w].speed > 1)) {
        c.ot = 0;
        return Infinity;
      }
      c.blink = 1;
      c.otT -= dt;
      if (c.otT > 0) return 2;
      if (!laneFree(c, otLat, 6, P(c).otClear, car)) {
        c.otT = 0.5; // keep signalling, wait for a gap
        return 0;
      }
      c.ot = 2;
      c.latGoal = otLat;
    }
    if (c.ot === 2) {
      c.blink = 1;
      c.latGoal = otLat;
      // Someone came round the corner after all: duck back in if not yet level with the obstacle.
      const o = c.blocker >= 0 ? cars[c.blocker] : null;
      const headOn = o && Math.cos(o.heading - c.heading) < -0.5 && scanOut.gap < 20;
      const room = laneFree(c, L.laneOff(e), c.halfL + 3, c.halfL + 4, car);
      if ((c.s > c.otPast && room) || (headOn && c.s < c.otStart - 1 && room) || L.sEnd(e, c.dir) - c.s < 4) {
        c.ot = 3;
        c.latGoal = L.laneOff(e);
      }
      return Math.abs(c.lat - otLat) < 0.5 ? 6 : 3;
    }
    c.blink = 2;
    c.latGoal = L.laneOff(e);
    // Back in, or close to the junction: done (a leftover offset is steered out on the junction path; standing at
    // the line it could not steer at all).
    if (Math.abs(c.lat - c.latGoal) < 0.1 || L.sEnd(e, c.dir) - c.s < 6) c.ot = 0;
    return 6;
  }

  // ---------- moto couriers ----------
  // Lateral spot (travel frame) on c's street where it fits past everything from beside it to SPLIT_LOOK ahead,
  // nearest its own lane: between the queue and the centre line, or along the curb when no car is parked there.
  // NaN: no room (or its own lane is free after all).
  const obs: number[] = [];
  function splitSpot(c: TCar, car: CarSample): number {
    const e = edges[c.edge];
    const home = L.laneOff(e);
    obs.length = 0;
    for (const o of cars) {
      if (o === c || !o.active || o.path || o.edge !== c.edge) continue;
      const os = o.dir === c.dir ? o.s : e.length - o.s;
      if (os < c.s - c.halfL - o.halfL - 1 || os > c.s + SPLIT_LOOK) continue;
      obs.push(o.dir === c.dir ? o.lat : -o.lat, o.halfW);
    }
    const fx = Math.sin(c.heading), fz = Math.cos(c.heading);
    const dx = car.x - c.x, dz = car.z - c.z;
    const along = dx * fx + dz * fz;
    if (along > -c.halfL - PLAYER_HALF_L - 1 && along < SPLIT_LOOK) obs.push(-(dx * fz - dz * fx) + c.lat, PLAYER_HALF_W + 0.2);
    // Two-way: at most straddling the centre line (oncoming traffic beyond the look-ahead keeps its lane).
    const lo = e.oneWay ? -e.width / 2 + c.halfW + SPLIT_EDGE : -0.2;
    const sA = c.dir > 0 ? c.s : e.length - c.s;
    const curbFree = opt.curbFree?.(e.id, c.dir > 0 ? -1 : 1, sA, sA + c.dir * SPLIT_LOOK) ?? true;
    const hi = curbFree ? e.width / 2 - c.halfW - SPLIT_EDGE : L.curbOff(e) - 1 - c.halfW - SPLIT_CLEAR;
    const fits = (lat: number) => {
      if (lat < lo || lat > hi) return false;
      for (let i = 0; i < obs.length; i += 2) if (Math.abs(lat - obs[i]) < obs[i + 1] + c.halfW + SPLIT_CLEAR - 1e-6) return false;
      return true;
    };
    if (fits(home)) return NaN;
    let best = NaN;
    for (let i = 0; i < obs.length; i += 2) {
      for (const side of [-1, 1]) {
        const lat = obs[i] + side * (obs[i + 1] + c.halfW + SPLIT_CLEAR);
        if (fits(lat) && !(Math.abs(lat - home) >= Math.abs(best - home))) best = lat;
      }
    }
    return best;
  }

  // Its own lane free around it (to merge back in): nobody from just behind it to a few metres ahead.
  function homeFree(c: TCar, car: CarSample) {
    const e = edges[c.edge];
    const home = L.laneOff(e);
    for (const o of cars) {
      if (o === c || !o.active || o.path || o.edge !== c.edge) continue;
      const os = o.dir === c.dir ? o.s : e.length - o.s;
      const ol = o.dir === c.dir ? o.lat : -o.lat;
      if (Math.abs(ol - home) > o.halfW + c.halfW + SPLIT_CLEAR) continue;
      // Clear behind and standing (it waits for us), or, once we have waited, rolling slowly with room to stop.
      if (os < c.s - c.halfL - o.halfL - 0.5 && o.speed < 0.5) continue;
      if (c.waitT > 2 && os < c.s - c.halfL - o.halfL - 1.5 && o.speed < 3) continue;
      if (os > c.s - c.halfL - o.halfL - 1.5 && os < c.s + c.halfL + o.halfL + 6) return false;
    }
    const fx = Math.sin(c.heading), fz = Math.cos(c.heading);
    const along = (car.x - c.x) * fx + (car.z - c.z) * fz;
    const right = -((car.x - c.x) * fz - (car.z - c.z) * fx) + c.lat;
    return !(along > -c.halfL - PLAYER_HALF_L - 1.5 && along < c.halfL + PLAYER_HALF_L + 6 && Math.abs(right - home) < PLAYER_HALF_W + c.halfW + SPLIT_CLEAR);
  }

  // A courier blocked by standing or crawling traffic (or a double parker, a wreck, the player stopped) rides past
  // it in the gap beside it, then slots back into its lane where there is room; it never filters into the junction,
  // waiting beside the queue's head instead. Returns a speed cap.
  function filterPast(c: TCar, dt: number, car: CarSample): number {
    const e = edges[c.edge];
    const dEnd = L.sEnd(e, c.dir) - c.s;
    if (c.ot === 0) {
      if (c.committed || c.special !== 'none' || c.blocker === -1 || c.blocker === -3 || scanOut.gap > SPLIT_START) return Infinity;
      const o = c.blocker >= 0 ? cars[c.blocker] : null;
      if (o ? o.path || o.edge !== c.edge || (o.mode === 'drive' && o.speed > SPLIT_SLOW) : pSpeed > SPLIT_SLOW) return Infinity;
      if (dEnd < SPLIT_END + 8) return Infinity;
      const lat = splitSpot(c, car);
      if (Number.isNaN(lat)) return Infinity;
      c.ot = 4;
      c.otT = SPLIT_SIGNAL;
      c.otPast = 0;
      c.splitLat = lat;
      stats.splits++;
      if (c.visible) stats.splitsSeen++;
    }
    c.blink = c.splitLat < L.laneOff(e) ? 1 : 2;
    c.otT -= dt;
    if (c.otT > 0) return 2; // a glance and a blink, rolling
    // Re-aim along the queue (cars sit at slightly different offsets); none left in the way: back in.
    if (c.otT < -0.3) {
      c.otT = 0;
      const lat = splitSpot(c, car);
      const home = L.laneOff(e);
      if (!Number.isNaN(lat) && lat < home === c.splitLat < home) c.splitLat = lat; // never across the queue
    }
    c.latGoal = c.splitLat;
    if (homeFree(c, car) && Math.abs(c.lat - c.splitLat) < 0.4) {
      // Past them (or a gap opened): slot back in, unless the lane ahead is still crawling.
      const ahead = scanOut.who >= 0 ? cars[scanOut.who] : null;
      if (!ahead || dEnd < SPLIT_END + 6 || ahead.speed > SPLIT_SLOW || scanOut.gap > 10) {
        c.ot = 0;
        c.blink = c.splitLat < L.laneOff(e) ? 2 : 1;
        c.latGoal = L.laneOff(e);
        return SPLIT_SPEED;
      }
    }
    // Waited beside the stop line a while (its lane keeps flowing past): stop filtering and merge like anyone.
    c.otPast = c.speed < 0.1 && dEnd < SPLIT_END + 1 ? c.otPast + dt : 0;
    if (c.otPast > SPLIT_GIVE_UP) {
      c.ot = 0;
      c.otPast = 0;
      c.latGoal = L.laneOff(e);
      return Infinity;
    }
    // Beside the queue: a little faster than it, never past its head into the junction.
    let qv = 0;
    for (const o of cars) {
      if (o.active && !o.path && o.edge === c.edge && o.dir === c.dir && o !== c && Math.abs(o.s - c.s) < o.halfL + c.halfL + 3) qv = Math.max(qv, o.speed);
    }
    const v = Math.min(SPLIT_SPEED, qv + SPLIT_REL, Math.sqrt(2 * SOFT_DECEL * Math.max(0, dEnd - SPLIT_END)));
    return Math.abs(c.lat - c.splitLat) < 0.4 ? v : Math.min(v, 3);
  }

  function breakDeadlock(c: TCar, car: CarSample) {
    stats.deadlocks++;
    stats.deadlockWait += c.waitT;
    stats.deadlockMax = Math.max(stats.deadlockMax, c.waitT);
    c.waitT = 0;
    const members: TCar[] = [];
    for (let k = c.blocker; k >= 0 && members.length < cars.length; k = cars[k].blocker) {
      members.push(cars[k]);
      if (cars[k] === c) break;
    }
    // 1. A member vanishes where nobody can see it.
    const gone = members.find((o) => despawnable(o, STUCK_FAR));
    if (gone) {
      deactivate(gone);
      stats.despawns++;
      return;
    }
    // 2. Nobody watching: squeeze through.
    if (members.every((o) => !o.visible)) {
      c.ignoreAi = GHOST_T;
      stats.ghosts++;
      return;
    }
    // 3. The member with the most room behind backs up (reverse lights) and lets the others go first.
    let best: TCar | null = null;
    let bestRoom = 3;
    for (const o of members) {
      if (o.mode !== 'drive' || o.path || o.backT > 0) continue;
      const room = roomBehind(o, car);
      if (room > bestRoom) [best, bestRoom] = [o, room];
    }
    if (!best) return; // wait and try again
    release(best);
    best.backT = Math.min(bestRoom - 1, BACK_MAX) / BACK_SPEED;
    best.giveWayT = GIVE_WAY_T;
    stats.reversals++;
  }

  // Free lane behind c (m), up to BACK_MAX + 1: other cars, the lane start and the player.
  function roomBehind(c: TCar, car: CarSample) {
    const e = edges[c.edge];
    let room = Math.min(BACK_MAX + 1, c.s - L.sStart(e, c.dir));
    for (const o of cars) {
      if (o === c || !o.active || o.path || o.edge !== c.edge || o.dir !== c.dir || o.s > c.s || Math.abs(o.lat - c.lat) > 2) continue;
      room = Math.min(room, c.s - o.s - c.halfL - o.halfL);
    }
    const fx = Math.sin(c.heading), fz = Math.cos(c.heading);
    const along = (car.x - c.x) * fx + (car.z - c.z) * fz;
    const side = Math.abs((car.x - c.x) * fz - (car.z - c.z) * fx);
    if (along < 0 && side < 2.5) room = Math.min(room, -along - c.halfL - PLAYER_HALF_L);
    return room;
  }

  return {
    cars,
    convoySize,
    stats,
    // shouts: where drivers' shouts at the player go (optional: the headless sims leave it out).
    update(
      dt: number, car: CarSample, view: TrafficView, hourNow: number, isLive: boolean, out: CityEvent[], horns: { x: number; z: number }[],
      shouts?: DriverYell[],
    ) {
      time += dt;
      hour = hourNow;
      live = isLive;
      events = out;
      preChecks = 0;
      honks = horns;
      yells = shouts ?? null;
      px = car.x;
      pz = car.z;
      pfx = Math.sin(car.heading);
      pfz = Math.cos(car.heading);
      pSpeed = car.speed;
      districtT -= dt;
      if (districtT <= 0) {
        district = districtAt(px, pz);
        jamEdges = jam ? streetsAhead(JAM_HOPS) : [];
        districtT = 1;
      }
      for (const c of cars) {
        if (!c.active) continue;
        c.visible = dist2P(c.x, c.z) < NEAR_SEEN * NEAR_SEEN || view.visible(c.x, c.y + 0.8, c.z, c.halfL + 1.5);
        c.unseenT = c.visible ? 0 : c.unseenT + dt;
      }
      population(dt, view);
      if (convoy) updateConvoy(dt, view);
      if (car.vx !== speeds[0] || car.vz !== speeds[1]) {
        speeds.copyWithin(2, 0);
        speeds[0] = car.vx;
        speeds[1] = car.vz;
      }
      hitId = -1;
      owed = Math.max(0, owed - dt);
      if (live && car.impact >= HIT_IMPACT && owed > 0) {
        events.push({ type: 'trafficHit', impact: car.impact });
        owed = 0;
      } else if (live && car.impact >= HIT_IMPACT) {
        let best = HIT_REACH;
        for (const c of cars) {
          const g = c.active ? boxGap(c, car) : Infinity;
          if (g < best && (!car.ram || touched(c, car, dt))) [best, hitId] = [g, c.id];
        }
      }
      for (const c of cars) {
        if (!c.active) continue;
        if (live && car.ram) plough(c, dt, car, view);
        else c.ghost = false;
        step(c, dt, car);
      }
      cut = false;
    },
    // jammed: Live Traffic; wedding: a convoy is out.
    setDensity(mul: number, jammed = false, wedding = false) {
      if (mul === density && jammed === jam && wedding === convoy) return;
      density = mul;
      jam = jammed;
      convoy = wedding;
      if (cut) refill();
    },
    // A scene cut (shift start, respawn, new layout): every car re-placed around (x, z), none closer than RESET_MIN.
    reset(x: number, z: number, heading?: number) {
      px = x;
      pz = z;
      if (heading !== undefined) {
        pfx = Math.sin(heading);
        pfz = Math.cos(heading);
      }
      district = districtAt(x, z);
      for (const o of occ) o.length = 0;
      refill();
      cut = true;
    },
    // Crossings traffic must yield to this frame (pedestrians); the list is read, not copied, until replaced.
    setYields(list: readonly YieldObstacle[]) {
      yields = list;
    },
    knockedPose(c: TCar, x: number, y: number, z: number, heading: number, speed: number, upright: boolean, vx = 0, vz = 0) {
      c.x = x;
      c.y = y;
      c.z = z;
      c.heading = heading;
      c.speed = speed;
      c.upright = upright;
      c.vx = vx;
      c.vz = vz;
    },
  };
}

export type TrafficBrain = ReturnType<typeof createTrafficBrain>;
