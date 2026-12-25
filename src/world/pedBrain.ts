import type { CarSample, CityEvent, DistrictId, RoadGraph } from '../game/types';
import type { MapData } from './mapData';
import { BAND, WALK_OFF, createPedNav, inPoly, type Leg, type PedNav, type Side, type Spot } from './pedNav';
import { CLIP_SPEED, KID_SCALE, type Archetype, type BarkKind, type BarkTopic, type Clip, type PedBark, type PedDressing } from './pedCast';
import { hyp } from '../hyp';

// Pedestrian logic without rendering (pedestrians.ts draws it, tools/pedSim.ts runs it headless). Design notes:
// scratchpad ped_design.md. Every ped has a goal (shop, door, bus stop, stall, simit cart queue, chat group, home)
// and a route on the sidewalk network; reactions (look, scatter, tumble, angry) pre-empt the goal and hand
// back to it. Peds spawn and despawn only where the camera can't see them.

// ---------- tuning ----------
const NEAR_SEEN = 25; // m: always counts as seen (the chase camera swings)
const VIEW_FAR = 260;
const SPAWN_MIN = 28;
const SPAWN_MAX = 110; // the crowd lives in a bubble around the player: people further out are never seen at street level
const RESET_MIN = 25;
const DESPAWN_FAR = 135;
const SURPLUS_FAR = 55;
const UNSEEN_T = 0.6; // s unseen before a despawn
const SPAWN_EVERY = 0.04;
const AHEAD_MIN_SPEED = 4; // m/s: above this, spawns favour the way the player is heading
const STUCK_T = 18;
const SIDEWALK_MAX = 2.25; // m from the curb: facades beyond
const ROAD_OK = 0.1; // m a reaction target may lie past the curb line (the kerb itself, not the street)
const KERB_IN = 0.15; // m from the curb line: the nearest a walker's centre comes to the street
const LAT_RATE = 0.8; // m/s sideways on the sidewalk
const TURN_RATE = 7; // rad/s
const FADE = 0.22; // s clip crossfade
const RUN = 3.6;
const CURB_WAIT_OFF = 0.35;
const CROSS_HALF = 1.3; // claim corridor half length along the street
const PLAYER_DECEL = 6; // m/s² the player is assumed to brake at for teyze
const AI_DECEL = 3.5;
const LOOK_RANGE = 10;
const THREAT_RANGE = 32;
const HIT_PAD = 0.28;
const HIT_SPEED = 2.5;
const BUMP_SPEED = 0.7;
const HIT_CD = 4;
const NEAR_SPEED = 8;
const NEAR_GAP = 1.5;
const NEAR_CD = 2;
const BARK_CD = 1.2; // s between sound-only barks of one kind (voiced lines: the bark player picks)
// A close pass: the player's car going by an upright adult this fast, its box side this close; the line comes as the
// car's front is CLOSE_LEAD s from drawing level, once per person per CLOSE_CD.
const CLOSE_SPEED = 5.6; // m/s (20 km/h)
const CLOSE_GAP = 1.8;
const CLOSE_LEAD = 0.3;
const CLOSE_CD = 12;
const GRAVITY = 12;
const LIE_T = 1.5;
const TURN_IN_R = 22; // m: cars off the street but this close to a crossing (turning in) count for the gap
const SHOVE_MAX = 5; // m/s a car pushes someone lying in its way
const FLING_MAX = 11; // m/s: a hit person flies, but never further per frame than the eye can follow
const GETUP_T = 1.35;
const ANGRY_T = 1.7;
const FALL_LEN = 2.08; // s, the fall clip
const CART_SPACING = 0.78;
const QUEUE_MAX = 4;
const SERVE_T: [number, number] = [2.5, 4];
const CHAT_R = 0.5;
const CHAT_OFF = 1.6;
const PED_R = 0.24;
const STEP_BACK = 0.8; // m a startled pedestrian steps back from a car
// Raised hands (the startle and angry clips) are for real scares. A car that keeps to its lane scares nobody on the
// pavement: its flank has to be over the kerb, or its line has to run right into them, moments away.
const ON_KERB = 0.9; // m the car's centre lies inside the carriageway with its flank on the curb line
const KERB_LEAD = 0.5; // s: also when it is about to be there
const SCARE_PAD = 0.35; // m beyond the car's side
const SCARE_T = 1.1; // s
const ANGRY_CD = 3; // s between two people shaking a fist at the player (whoever was hit always does)
const ANGRY_SLOW = 0.35; // chance after a scare from a slow car
const SIT_FWD = 0.4;
const PLAZA_R = 95; // m: terrace seats this close to the player are kept occupied
const PLAZA_FILL = 0.6;
const SIT_T: [number, number] = [60, 240];
const WAITER_R = 25; // m from the counter the waiter serves
const WAITER_MAX = 2;
const SEP_R = 0.62; // m between people standing about
const SEP_CAR = 0.6; // m clearance round a stopped car for people reacting next to it
const DWELL_SLOTS = [0, 0.7, -0.7, 1.4, -1.4, 2.1, -2.1];
const CLAIM_LEAD = 0.8; // s a crossing is claimed before stepping off the curb
const ZEBRA_SLOT = 1.3; // m along the street a curb slot may lie from the zebra's centre (stripes ±1.6 m)
const HOLD_MAX = 5; // s a car may wait on crossers before nobody new steps off in front of it
const HOLD_BUDGET = 8.5; // s: no crossing started in front of a waiting car may end later than this into its wait
const WAIT_R = 32; // m: a slow car this close behind a crosser is waiting on it (cars stop well short of wide crossings)
const WAIT_SPEED = 2.5; // m/s: creeping still counts as waiting
const DISTRICT_W: Record<DistrictId, number> = { carsi: 1.5, meydan: 1.3, sahil: 1.05, mahalle: 0.7, sanayi: 0.45 }; // side streets stay quiet
const CARSI_MAIN = { x: -164, z: 78 }; // the bazaar's main lane (authored map): the busiest street in town
const CARSI_MAIN_DRAW = 3.5;
// S7: the player's car is never cut off. Nobody steps off a curb (legal crossing or not) while the player could
// reach the crossing within this, and cars turning in from further away count too (speed × this).
const PLAYER_GAP = 4; // s
// Crowd zones (map anchors): a share of the budget lives where people really gather, the side streets get sparser.
const ZONE_NEAR = 130; // m from a zone's bounding box: it is lived in
const ZONE_SHARE = 0.4; // of `base`, at full zone density (Σ density 2.5) near the player
const ZONE_CAP = 0.2; // of `base` (at least ZONE_MIN) in any one zone: a crowd, not a crush
const ZONE_MIN = 4;
const ZONE_STREET_MIN = 0.35; // of the target always left to the streets
const ZONE_SPAWN_EVERY = 0.08;
const SEAT_DROP = 0.45; // m: anchor seats are the seat surface; feet stand this much lower
const ESNAF_MAX = 4; // shopkeepers out at their doors near the player (from the street budget)
// Reactions (S7)
const HONK_R = 22;
const HONK_CONE = 0.55; // cos of the half angle ahead of the car
const HONK_CD = 1.5; // s between horn reactions (holding the horn)
const HONK_PED_CD = 7; // s before one person reacts to the horn again
const HORN_BARK_CD = 8;
const FILM_R = 25;
const FILM_CD = 6;
const CRASH_IMPACT = 6; // m/s: a crash people get their phones out for
const GATHER_R = 18;
const ARGUE_CHANCE = 0.3;
const PASS_R = 10; // m: an ambient remark at a player driving slowly by
const PASS_EVERY = 2; // s between rolls
const PASS_CHANCE = 0.25;
const PASS_CD = 20;
const STOP_SEE_R = 25; // m: teyze raises her hand at the player's car this close

type Persona = {
  speed: [number, number];
  walk: Clip[]; // walking clips (one picked per ped)
  margin: number; // s of free road wanted beyond the crossing time
  brakeTrust: boolean; // steps out if cars can still stop (and raises a hand)
  goals: Partial<Record<GoalKind, number>>;
};
// 'post': an esnaf standing at his shop door (spawned there, not a goal anyone picks).
type GoalKind = 'shop' | 'door' | 'bus' | 'stall' | 'simit' | 'chat' | 'home' | 'vend' | 'tea' | 'post';
// Nobody crosses mid-block (owner, Dec 17): only on the painted zebras.
const PERSONA: Record<Archetype, Persona> = {
  teyze: { speed: [0.85, 1.0], walk: ['walk_carry'], margin: 1.0, brakeTrust: true, goals: { shop: 3, stall: 3, simit: 1, chat: 2, door: 1.5, home: 1 } },
  amca: { speed: [0.95, 1.1], walk: ['walk_back', 'walk_back', 'walk'], margin: 3.2, brakeTrust: false, goals: { tea: 3.5, chat: 3, simit: 1.5, shop: 1, door: 1.5, bus: 0.5, stall: 1 } },
  business: { speed: [1.35, 1.6], walk: ['walk', 'walk_phone'], margin: 2.0, brakeTrust: false, goals: { bus: 3, door: 2, shop: 1, simit: 1, home: 1, tea: 0.5 } },
  genc_m: { speed: [1.3, 1.55], walk: ['walk', 'walk', 'walk_phone'], margin: 1.0, brakeTrust: false, goals: { chat: 2.5, simit: 1.5, bus: 1.5, shop: 1, door: 1, home: 0.5, tea: 0.8 } },
  genc_f: { speed: [1.25, 1.5], walk: ['walk', 'walk_phone'], margin: 1.2, brakeTrust: false, goals: { chat: 2.5, simit: 1, bus: 1.5, shop: 1.5, door: 1, stall: 0.5 } },
  kadin: { speed: [1.2, 1.4], walk: ['walk', 'walk_phone'], margin: 2.4, brakeTrust: false, goals: { shop: 3, door: 2, bus: 1.5, chat: 1.5, stall: 1.5, home: 1 } },
  simitci: { speed: [1.05, 1.2], walk: ['walk'], margin: 2.2, brakeTrust: false, goals: { vend: 1 } },
  // esnaf stands at a shop door (or in a çarşı zone), taraftar lives at the stadium, oltacı on the iskele: all
  // three come from the crowd zones / shop doors, not the street cast.
  esnaf: { speed: [1.0, 1.2], walk: ['walk'], margin: 2.4, brakeTrust: false, goals: { shop: 2, tea: 1, chat: 1 } },
  taraftar: { speed: [1.3, 1.5], walk: ['walk'], margin: 1.2, brakeTrust: false, goals: { chat: 2.5, simit: 1, bus: 1, home: 1 } },
  oltaci: { speed: [0.9, 1.05], walk: ['walk_carry'], margin: 3, brakeTrust: false, goals: { home: 2, chat: 1, tea: 1 } },
};
// District flavour on top of the persona: mahalle teyzes chat on doorsteps, çarşı shops, meydan waits for buses,
// sahil strolls (long 'home' walks).
const DISTRICT_GOALS: Record<DistrictId, Partial<Record<GoalKind, number>>> = {
  carsi: { shop: 1.6, stall: 1.6, simit: 1.3 },
  mahalle: { chat: 1.2, door: 2.4, tea: 1.3, shop: 0.6, bus: 0.6 }, // fewer doorstep knots
  meydan: { bus: 1.5, chat: 1.4, simit: 1.4 },
  sahil: { home: 2.2, chat: 1.5, simit: 1.3, tea: 1.3 },
  sanayi: {},
};
// kadin: weight 0 everywhere since S7 (the look stays in pedCast; folded into genc_f / teyze).
const CAST: Record<DistrictId, Partial<Record<Archetype, number>>> = {
  carsi: { teyze: 3, amca: 2, genc_m: 1.5, genc_f: 2, business: 0.7, simitci: 0.5 },
  mahalle: { teyze: 3.5, amca: 2.5, genc_m: 1, genc_f: 1.5, business: 0.5, simitci: 0.3 },
  meydan: { genc_m: 2, genc_f: 2.5, business: 1.5, teyze: 2, amca: 1.5, simitci: 0.5 },
  sahil: { genc_m: 2, genc_f: 2.5, amca: 2, teyze: 1.5, business: 0.8, simitci: 0.6 },
  sanayi: { amca: 2, genc_m: 2, business: 0.5, teyze: 0.4, genc_f: 0.5 },
};
type ZoneKind = CrowdZone['kind'];
// iskele: the idle spots (pier edge) are the oltacıs'; this cast is the commuters.
const ZONE_CAST: Record<ZoneKind, Partial<Record<Archetype, number>>> = {
  stadium: { taraftar: 5, genc_m: 2 },
  iskele: { business: 1.5, genc_f: 1.2, genc_m: 1, amca: 1, teyze: 0.6 },
  carsi: { teyze: 3, esnaf: 2, amca: 2, genc_f: 1, genc_m: 0.8, simitci: 0.7 },
  meydan: { genc_m: 2, genc_f: 2, teyze: 1.5, amca: 1.5, business: 1, simitci: 0.6 },
  durak: { business: 2, genc_f: 2, teyze: 1.5 },
  caybahcesi: { amca: 3, teyze: 1, genc_m: 1 },
  park: { teyze: 1.5, amca: 1.5, genc_f: 1, genc_m: 1 },
};
const ZONE_SPOT_CAP: Record<ZoneKind, number> = { stadium: 3, iskele: 1, carsi: 2, meydan: 2, durak: 2, caybahcesi: 2, park: 2 };
const FILMERS = new Set<Archetype>(['genc_m', 'genc_f', 'business']);
const KID_CHANCE = 0.25;

export type PedCar = { x: number; z: number; vx: number; vz: number; heading: number; halfL: number; halfW: number };
export interface PedView {
  visible(x: number, y: number, z: number, r: number): boolean; // camera frustum
  camX: number;
  camZ: number;
}
export type { BarkKind, BarkTopic, PedBark };
export type CrossingClaim = { edgeId: number; s: number; halfWidth: number; lat: number; until: number };
export type Cart = { edge: number; side: Side; s: number; off: number; x: number; y: number; z: number; yaw: number; queue: number[]; vendor: number; serveT: number };
type Seat = Spot & { off: number; x: number; z: number; yaw: number; taken: number };

// gather: walks up to someone knocked down and stands round them; film: phone up at an incident; argue: two
// bystanders having it out.
// scatter: a startled step back from a car bearing down (towards the wall; never into the street).
type React = 'none' | 'look' | 'scatter' | 'tumble' | 'down' | 'getup' | 'angry' | 'stagger' | 'gather' | 'film' | 'argue';
// fixed: seated on a terrace / the tea-house waiter (off the street network); zone: lives inside a crowd zone's
// outline (straight walks between its spots, off the sidewalk graph).
type Mode = 'nav' | 'dwell' | 'fixed' | 'zone';

export interface Ped {
  id: number;
  active: boolean;
  gen: number;
  arch: Archetype;
  kid: boolean;
  leader: number; // kid: index of the adult it follows
  follower: number;
  vendor: number; // simitçi at cart index, −1 none
  rand: number; // per-ped seed for looks
  speed: number; // preferred
  walkClip: Clip;
  margin: number;
  // position
  x: number; y: number; z: number; yaw: number;
  bx: number; bz: number; by: number; // nav base point
  ox: number; oz: number; // reaction offset
  air: number; vy: number; vx: number; vz: number; spin: number; pitch: number; roll: number;
  // nav
  mode: Mode;
  goal: GoalKind;
  goalSpot: Spot;
  goalOff: number; // m from the curb where the dwell happens
  legs: Leg[];
  li: number;
  edge: number; side: Side; s: number; off: number; offGoal: number; homeOff: number; dir: number;
  lt: number; // progress inside a line / cross leg (m)
  crossState: 0 | 1 | 2; // 0 approach curb, 1 waiting, 2 crossing
  crossBack: boolean; // a car bearing down early in the crossing: back to the curb we came from
  crossWait: number;
  hurry: boolean;
  squeezeT: number; // s held up on a blocked sidewalk
  leadT: number;
  handDone: boolean; // s left standing at the curb after deciding to cross (already claimed)
  handT: number; // teyze's raised hand on a crossing
  crossDs: number; crossRow: number; // curb slot: along the street, and rows back from the kerb
  plaza: number; // terrace seat index, or the counter a waiter serves (mode 'fixed')
  wx: number; wz: number; // the waiter's next stop
  moving: number; // actual speed this frame
  // dwell
  dwellT: number; dwellMax: number; tx: number; tz: number; tyaw: number; chat: number; cart: number; seat: number;
  // reaction
  react: React; rt: number; fromX: number; fromZ: number; toX: number; toZ: number; reactDur: number; minGap: number; carFast: boolean;
  hitCd: number; scared: boolean; nearT: number; // nearT: no close-pass line before this time
  focus: number; focusGen: number; // gather / argue: who they are looking at
  ax: number; az: number; // film: the point filmed
  cue: number; // s into the reaction to bark (−1 none)
  role: number; // argue: 0 / 1 (who's angry when)
  hornT: number; // time before the horn gets a reaction again
  stopV: number; glare: boolean; // teyze's hand at the player: his speed then; he didn't slow down
  // crowd zone (mode 'zone') / esnaf door post
  zone: number; zspot: number; zslot: number; zseat: number; zwalk: boolean; ty: number; post: number;
  // anim
  clip: Clip; ct: number; prev: Clip; pt: number; fade: number;
  // population
  seen: boolean; unseenT: number; stuckT: number;
}

export interface PedStats {
  spawns: number; despawns: number; resetFills: number; crossings: number; scatters: number;
  nearMisses: number; hits: number; bumps: number; looks: number; stuck: number; routeFails: number; enters: number;
}

export type PedBrain = ReturnType<typeof createPedBrain>;

// `seated`: extra slots for people seated on terraces (and their waiters), cheap: no nav, no reactions.
// avoid(): how good the free slice [a, b] of the sidewalk is to walk in (lower is better).
function sliceScore(p: Ped, a: number, b: number, keepRight: boolean, right: number) {
  const c = Math.min(Math.max(p.off, a + Math.min(0.1, (b - a) / 2)), b - Math.min(0.1, (b - a) / 2));
  const side = keepRight ? (c - p.off) * right * -0.8 : 0;
  return Math.abs(c - p.off) + Math.abs(c - p.homeOff) * 0.3 + side;
}

// S7 inputs from the map anchors (world/tiles/anchorTypes.ts): crowd zones and the shop doors esnaf stand at.
export type CrowdZone = {
  id: string;
  kind: 'carsi' | 'iskele' | 'durak' | 'meydan' | 'caybahcesi' | 'stadium' | 'park';
  cx: number; cz: number; // centre
  poly: [number, number][]; // XZ outline, walkable
  density: number; // 1 = busy street, 3 = çarşı at noon
  idle: { x: number; y: number; z: number }[];
  seats: { x: number; y: number; z: number; yaw: number }[];
};
export type ShopDoor = { x: number; y: number; z: number; yaw: number }; // facing the street

export function createPedBrain(
  graph: RoadGraph & { map: MapData },
  opt: { pool: number; base: number; seated?: number; rand?: () => number; dressing?: PedDressing; crowds?: CrowdZone[]; shopDoors?: ShopDoor[]; nav?: PedNav }, // a nav given has its dressing
) {
  const rand = opt.rand ?? Math.random;
  const nav: PedNav = opt.nav ?? createPedNav(graph);
  const { edges } = graph;
  const CURB = graph.map.curbH;
  const pick = <T,>(a: readonly T[]) => a[Math.floor(rand() * a.length)];
  const rr = (r: [number, number]) => r[0] + rand() * (r[1] - r[0]);
  const wrap = (a: number) => Math.atan2(Math.sin(a), Math.cos(a));
  function weighted<K extends string>(w: Partial<Record<K, number>>): K {
    const ks = Object.keys(w) as K[];
    let sum = 0;
    for (const k of ks) sum += w[k]!;
    let r = rand() * sum;
    for (const k of ks) if ((r -= w[k]!) <= 0) return k;
    return ks[0];
  }

  // ---------- fixed spots: simit carts, bus stops, tea-house seats, market stalls ----------
  // From the map's dressing when there is one (the kit's simit carts, bus stops, stools); otherwise our own carts
  // (ownCarts: pedestrians.ts draws them) and bus stops on the avenues.
  const placeNear = (e: number, s: number, side: Side, clear: number) =>
    graph.places.some((p) => p.edge === e && p.side === side && Math.abs(p.t * edges[e].length - s) < clear);
  const carts: Cart[] = [];
  const traps = new Set(graph.map.traps.map((t) => t.edge)); // their blocker set pieces may cover the sidewalk
  const busStops: Spot[] = [];
  const stalls: Spot[] = [];
  type PlazaSeat = { x: number; y: number; z: number; yaw: number; tx: number; tz: number; taken: number };
  const plazaSeats: PlazaSeat[] = [];
  const counters: { x: number; y: number; z: number; waiter: number }[] = [];
  const shopSpots: Spot[] = [];
  const draw = new Float32Array(edges.length).fill(1); // spawn pull per street (market clutter, the bazaar's main lane)
  let carsiMain = -1;
  {
    let bd = 12;
    for (const e of edges) {
      if (e.district !== 'carsi' || e.fake) continue;
      const pr = nav.project(e.id, CARSI_MAIN.x, CARSI_MAIN.z);
      if (pr.s > 0 && pr.s < e.length && Math.abs(pr.lat) < bd) [bd, carsiMain] = [Math.abs(pr.lat), e.id];
    }
  }
  const seats: Seat[] = [];
  const dressing = opt.dressing;
  if (dressing && !opt.nav) nav.setDressing(dressing);
  const ownCarts = !dressing?.simit.length;
  const addCart = (edge: number, side: Side, s: number, off: number) => {
    // the cart, its vendor and a full queue all on the pavement
    for (const [ds, o] of [[0, off], [1.25, off], [-0.4 - (QUEUE_MAX - 1) * CART_SPACING, off + 0.85]]) {
      const q = nav.at(edge, s + ds, nav.lat(edge, side, o));
      if (nav.roadDepth(q.x, q.z) > -PED_R) return false;
    }
    const p = nav.at(edge, s, nav.lat(edge, side, off));
    carts.push({ edge, side, s, off, x: p.x, y: p.y + CURB, z: p.z, yaw: Math.atan2(p.dirX, p.dirZ), queue: [], vendor: -1, serveT: rr(SERVE_T) });
    return true;
  };
  if (!ownCarts) {
    for (const c of dressing!.simit) {
      const w = nav.sidewalkOf(c.x, c.z);
      if (w && !traps.has(w.edge) && w.off < 1.6) addCart(w.edge, w.side, w.s, Math.max(0.3, w.off));
    }
  } else {
    const want: Record<DistrictId, number> = { carsi: 2, meydan: 2, sahil: 2, mahalle: 1, sanayi: 0 };
    const ids = [...nav.okIds].sort((a, b) => edges[b].length - edges[a].length);
    for (const d of Object.keys(want) as DistrictId[]) {
      let n = 0;
      for (const id of ids) {
        if (n >= want[d] || edges[id].district !== d || edges[id].length < 40) continue;
        const side: Side = id % 2 ? 1 : -1;
        const [r0, r1] = nav.sRange(id);
        const s = r0 + (r1 - r0) * (n ? 0.62 : 0.4);
        if (traps.has(id) || placeNear(id, s, side, 9)) continue;
        const q = nav.at(id, s, 0);
        if (carts.some((c) => hyp(c.x - q.x, c.z - q.z) < 60)) continue;
        if (addCart(id, side, s, 0.55)) n++;
      }
    }
  }
  if (dressing?.bus.length) {
    for (const b of dressing.bus) {
      const w = nav.sidewalkOf(b.x, b.z);
      if (w && !traps.has(w.edge)) busStops.push({ edge: w.edge, side: w.side, s: w.s });
    }
  }
  if (dressing) {
    for (const st of dressing.stools) {
      let best: { x: number; z: number } | null = null;
      for (const t of dressing.tables) if (Math.abs(t.x - st.x) < 1.2 && Math.abs(t.z - st.z) < 1.2 && (!best || hyp(t.x - st.x, t.z - st.z) < hyp(best.x - st.x, best.z - st.z))) best = t;
      if (!best) continue;
      const yaw = Math.atan2(best.x - st.x, best.z - st.z);
      const w = nav.sidewalkOf(st.x, st.z);
      if (w && !traps.has(w.edge)) {
        if (nav.roadDepth(st.x + Math.sin(yaw) * SIT_FWD, st.z + Math.cos(yaw) * SIT_FWD) < -PED_R) seats.push({ ...w, x: st.x, z: st.z, yaw, taken: -1 });
      }
      // off the street network (a tea terrace): seated regulars, spawned straight onto the stool
      else if (!w && graph.locate(st.x, st.z).kind === 'off') plazaSeats.push({ x: st.x + Math.sin(yaw) * SIT_FWD, y: st.y, z: st.z + Math.cos(yaw) * SIT_FWD, yaw, tx: best.x, tz: best.z, taken: -1 });
    }
    for (const c of dressing.counters) {
      const near = plazaSeats.filter((st) => hyp(st.x - c.x, st.z - c.z) < WAITER_R);
      if (near.length < 4) continue;
      // stand on the terrace side of the counter
      const mx = near.reduce((a, st) => a + st.x, 0) / near.length, mz = near.reduce((a, st) => a + st.z, 0) / near.length;
      const d = hyp(mx - c.x, mz - c.z) || 1;
      counters.push({ x: c.x + ((mx - c.x) / d) * 0.9, y: c.y, z: c.z + ((mz - c.z) / d) * 0.9, waiter: -1 });
    }
    for (const sh of dressing.shops) {
      const w = nav.sidewalkOf(sh.x, sh.z);
      if (w && !traps.has(w.edge) && nav.ok[w.edge]) shopSpots.push({ edge: w.edge, side: w.side, s: w.s });
    }
    for (const m of dressing.market) {
      const pos = graph.locate(m.x, m.z);
      if (pos.kind === 'edge') draw[pos.edge] = Math.min(2.5, draw[pos.edge] + 0.06);
    }
  }
  if (carsiMain >= 0) draw[carsiMain] = CARSI_MAIN_DRAW;
  for (const id of nav.okIds) {
    const e = edges[id];
    const [r0, r1] = nav.sRange(id);
    if (r1 - r0 < 30 || traps.has(id)) continue;
    if (e.speed === 'avenue' && !dressing?.bus.length) {
      const side: Side = id % 3 ? 1 : -1;
      const s = r0 + (r1 - r0) * 0.3;
      if (!placeNear(id, s, side, 8)) busStops.push({ edge: id, side, s });
    }
    if (e.district === 'carsi') {
      const us = id === carsiMain ? [0.12, 0.27, 0.42, 0.58, 0.73, 0.88] : [0.22, 0.5, 0.78];
      for (const u of us) for (const side of [1, -1] as const) stalls.push({ edge: id, side, s: r0 + (r1 - r0) * u });
    }
  }

  // ---------- crowd zones and shop doors (map anchors) ----------
  type Zone = {
    kind: ZoneKind; poly: [number, number][]; density: number; cx: number; cz: number; y: number;
    x0: number; x1: number; z0: number; z1: number;
    edges: number[]; // streets near the outline: a zone ped's reference street
    idle: { x: number; y: number; z: number; yaw: number }[]; // yaw: how someone standing there alone faces
    seats: { x: number; y: number; z: number; yaw: number }[]; // x/z/y: where the sitter's feet go
    seatBy: number[];
    slots: number[]; // idle spot × cap: ped id or −1
    cap: number; walkers: number; want: number; n: number; near: boolean;
  };
  const zones: Zone[] = [];
  const edgeBox = edges.map((e) => {
    const xs = e.pts.map((p) => p[0]), zs = e.pts.map((p) => p[2]);
    return [Math.min(...xs) - e.width, Math.max(...xs) + e.width, Math.min(...zs) - e.width, Math.max(...zs) + e.width];
  });
  for (const c of opt.crowds ?? []) {
    let x0 = Infinity, x1 = -Infinity, z0 = Infinity, z1 = -Infinity, area = 0;
    c.poly.forEach(([x, z], i) => {
      [x0, x1, z0, z1] = [Math.min(x0, x), Math.max(x1, x), Math.min(z0, z), Math.max(z1, z)];
      const [nx, nz] = c.poly[(i + 1) % c.poly.length];
      area += x * nz - nx * z;
    });
    const near = edges.filter((e) => edgeBox[e.id][0] < x1 + 12 && edgeBox[e.id][1] > x0 - 12 && edgeBox[e.id][2] < z1 + 12 && edgeBox[e.id][3] > z0 - 12).map((e) => e.id);
    if (!near.length) {
      let bd = Infinity, be = 0;
      for (const e of edges) {
        const pr = nav.project(e.id, c.cx, c.cz);
        if (Math.abs(pr.lat) < bd) [bd, be] = [Math.abs(pr.lat), e.id];
      }
      near.push(be);
    }
    const cap = ZONE_SPOT_CAP[c.kind];
    const zi = zones.length;
    // Zone outlines may take in a bit of street: nobody stands or sits on the carriageway.
    const idle = c.idle.filter((sp) => nav.roadDepth(sp.x, sp.z) < -PED_R);
    const zSeats = c.seats.map((s) => ({ x: s.x + Math.sin(s.yaw) * SIT_FWD, y: s.y - SEAT_DROP, z: s.z + Math.cos(s.yaw) * SIT_FWD, yaw: s.yaw }))
      .filter((st) => nav.roadDepth(st.x, st.z) < -PED_R);
    const z: Zone = {
      kind: c.kind, poly: c.poly, density: c.density, cx: c.cx, cz: c.cz, y: c.idle[0]?.y ?? 0, x0, x1, z0, z1, edges: near,
      idle: [], seats: zSeats, seatBy: zSeats.map(() => -1), slots: new Array(idle.length * cap).fill(-1), cap,
      walkers: Math.min(8, Math.max(1, Math.round(Math.abs(area) / 2 / 25))), want: 0, n: 0, near: false,
    };
    // A lone stander faces the water at the iskele (out over the nearest pier edge), the street at a durak.
    idle.forEach((s, i) => {
      let yaw = zi * 1.7 + i * 2.4;
      if (c.kind === 'iskele') {
        let bd = Infinity, qx = s.x, qz = s.z;
        c.poly.forEach(([ax, az], k) => {
          const [bx, bz] = c.poly[(k + 1) % c.poly.length];
          const dx = bx - ax, dz = bz - az;
          const u = Math.min(1, Math.max(0, ((s.x - ax) * dx + (s.z - az) * dz) / (dx * dx + dz * dz || 1)));
          const d = hyp(ax + dx * u - s.x, az + dz * u - s.z);
          if (d < bd) [bd, qx, qz] = [d, ax + dx * u, az + dz * u];
        });
        yaw = Math.atan2(qx - c.cx, qz - c.cz);
      } else if (c.kind === 'durak') {
        const e = zoneEdge(z, s.x, s.z);
        const q = nav.at(e, nav.project(e, s.x, s.z).s, 0);
        yaw = Math.atan2(q.x - s.x, q.z - s.z);
      }
      z.idle.push({ ...s, yaw });
    });
    zones.push(z);
  }
  // The zone's street nearest to (x, z).
  function zoneEdge(z: Zone, x: number, zz: number) {
    let bd = Infinity, be = z.edges[0];
    for (const e of z.edges) {
      const pr = nav.project(e, x, zz);
      const d = Math.abs(pr.lat) - edges[e].width / 2 + (pr.s <= 0 || pr.s >= edges[e].length ? 5 : 0);
      if (d < bd) [bd, be] = [d, e];
    }
    return be;
  }
  // Inside the outline, clear of every carriageway and junction box.
  const zoneFree = (z: Zone, x: number, zz: number) => inPoly(x, zz, z.poly) && nav.roadDepth(x, zz) < -0.3;
  // A straight walk that stays inside the outline and off the street.
  function segOk(z: Zone, ax: number, az: number, bx: number, bz: number) {
    const n = Math.max(2, Math.ceil(hyp(bx - ax, bz - az) / 2.5));
    for (let k = 1; k < n; k++) if (!zoneFree(z, ax + ((bx - ax) * k) / n, az + ((bz - az) * k) / n)) return false;
    return true;
  }

  // Shopkeepers stand on the sidewalk in front of a pickup shop's door, facing the street.
  type Post = Spot & { off: number; yaw: number; taken: number };
  const posts: Post[] = [];
  for (const d of opt.shopDoors ?? []) {
    const w = nav.sidewalkOf(d.x + Math.sin(d.yaw) * 0.8, d.z + Math.cos(d.yaw) * 0.8);
    if (!w || traps.has(w.edge) || !nav.ok[w.edge]) continue;
    const off = Math.max(BAND[0], Math.min(w.off, nav.wallOff(w.edge, w.side, w.s) - 0.05));
    const q = nav.at(w.edge, w.s, nav.lat(w.edge, w.side, off));
    if (nav.roadDepth(q.x, q.z) > -PED_R) continue;
    posts.push({ edge: w.edge, side: w.side, s: w.s, off, yaw: Math.atan2(w.side * q.dirZ, -w.side * q.dirX), taken: -1 });
  }

  // ---------- peds ----------
  const VENDOR_MAX = 4; // simitçis at the carts near the player (extra slots)
  const seatedMax = opt.seated ?? 0;
  const pool = opt.pool + VENDOR_MAX + seatedMax + WAITER_MAX;
  const peds: Ped[] = [];
  for (let i = 0; i < pool; i++) {
    peds.push({
      id: i, active: false, gen: 0, arch: 'genc_m', kid: false, leader: -1, follower: -1, vendor: -1, rand: 0, speed: 1.3, walkClip: 'walk', margin: 2,
      x: 0, y: 0, z: 0, yaw: 0, bx: 0, bz: 0, by: 0, ox: 0, oz: 0, air: 0, vy: 0, vx: 0, vz: 0, spin: 0, pitch: 0, roll: 0,
      mode: 'nav', goal: 'door', goalSpot: { edge: 0, side: 1, s: 0 }, goalOff: 2, legs: [], li: 0, edge: 0, side: 1, s: 0, off: WALK_OFF, offGoal: WALK_OFF,
      homeOff: WALK_OFF, dir: 1, lt: 0, crossState: 0, crossBack: false, crossWait: 0, hurry: false, squeezeT: 0, leadT: 0, handDone: false, handT: 0, moving: 0, crossDs: 0, crossRow: 0, plaza: -1, wx: 0, wz: 0,
      dwellT: 0, dwellMax: 0, tx: 0, tz: 0, tyaw: 0, chat: -1, cart: -1, seat: -1,
      react: 'none', rt: 0, fromX: 0, fromZ: 0, toX: 0, toZ: 0, reactDur: 0, minGap: 99, carFast: false, hitCd: 0, scared: false, nearT: 0,
      focus: -1, focusGen: 0, ax: 0, az: 0, cue: -1, role: 0, hornT: 0, stopV: 0, glare: false,
      zone: -1, zspot: -1, zslot: -1, zseat: -1, zwalk: false, ty: 0, post: -1,
      clip: 'idle', ct: 0, prev: 'idle', pt: 0, fade: 1, seen: false, unseenT: 0, stuckT: 0,
    });
  }
  type Chat = { edge: number; side: Side; s: number; members: number[]; endT: number; open: boolean };
  const chats: Chat[] = [];
  const stats: PedStats = { spawns: 0, despawns: 0, resetFills: 0, crossings: 0, scatters: 0, nearMisses: 0, hits: 0, bumps: 0, looks: 0, stuck: 0, routeFails: 0, enters: 0 };
  const barks: PedBark[] = [];
  const barkCd: Partial<Record<BarkKind, number>> = {};
  let events: CityEvent[] = [];
  let live = false;
  let time = 0;
  let clock = 0;
  let density = 1;
  let px = 0;
  let pz = 0;
  let district: DistrictId = 'mahalle';
  let districtT = 0;
  let spawnT = 0;
  let vendorT = 0;
  let nearCd = 0;
  let honkCd = 0;
  let angryT = 0; // nobody new shakes a fist before this time
  let playerOnKerb = false; // the player's car is over a curb line, or off the streets
  let hornBarkT = 0;
  let filmCd = 0;
  let passT = 0;
  let passCd = 0;
  let zoneT = 0;
  let zoneSpawnT = 0;
  let zoneRR = 0;
  let zoneWantSum = 0;
  let frameDt = 1 / 60;
  let player: CarSample = { x: 0, z: 0, vx: 0, vz: 0, heading: 0, speed: 0, impact: 0, drifting: false, beta: 0, driftTime: 0 };
  let ai: readonly PedCar[] = [];
  let view: PedView = { visible: () => false, camX: 0, camZ: 0 };

  function bark(kind: BarkKind, p: Ped, topic?: BarkTopic) {
    if (!live) return;
    const t = p.kid ? undefined : topic;
    if (!t) {
      if ((barkCd[kind] ?? 0) > time) return;
      barkCd[kind] = time + BARK_CD;
    }
    barks.push({ kind, topic: t, arch: p.arch, kid: p.kid, ped: p.id, x: p.x, z: p.z });
  }

  function setClip(p: Ped, c: Clip, t = 0) {
    if (p.clip === c) return;
    p.prev = p.clip;
    p.pt = p.ct;
    p.fade = 0;
    p.clip = c;
    p.ct = t;
  }

  const districtAt = (x: number, z: number): DistrictId => {
    const pos = graph.locate(x, z);
    if (pos.kind === 'edge') return edges[pos.edge].district;
    if (pos.kind === 'node') return edges[graph.nodes[pos.node].edges[0]].district;
    return district;
  };
  // 08:00 morning rush, 17:00–19:00 evening rush (same curve as the traffic).
  const rush = (c: number) => 1 + 0.35 * Math.max(0, 1 - c / 0.14) + 0.4 * Math.max(0, Math.min(1, (c - 0.72) / 0.15));
  const target = () => Math.min(opt.pool, Math.round(opt.base * density * DISTRICT_W[district] * rush(clock)));

  // ---------- spots and goals ----------
  function spotPoint(sp: Spot, off: number) {
    return nav.at(sp.edge, sp.s, nav.lat(sp.edge, sp.side, off));
  }
  // Somewhere on island `isl` (the sidewalks reachable without crossing off it).
  function randomSpot(minD: number, maxD: number, fromX: number, fromZ: number, isl: number): Spot | null {
    const sides = nav.islandSides(isl);
    for (let k = 0; k < 14; k++) {
      const { edge: id, side } = pick(sides);
      const [r0, r1] = nav.sRange(id);
      if (r1 - r0 < 4) continue;
      const s = r0 + 1 + rand() * (r1 - r0 - 2);
      const q = nav.at(id, s, 0);
      const d = hyp(q.x - fromX, q.z - fromZ);
      if (d >= minD && d <= maxD) return { edge: id, side, s };
    }
    return null;
  }
  // Spawn candidates: edges reaching into the bubble, refreshed as the player moves (not city-wide random edges,
  // which almost never land in a 110 m bubble).
  let nearIds: number[] = [];
  let nearW: number[] = []; // cumulative spawn weight: sidewalk length × district × draw
  let nearX = Infinity;
  let nearZ = Infinity;
  function refreshNear() {
    if ((px - nearX) ** 2 + (pz - nearZ) ** 2 < 15 * 15) return;
    nearX = px;
    nearZ = pz;
    nearIds = [];
    nearW = [];
    let sum = 0;
    for (const id of nav.okIds) {
      const [r0, r1] = nav.sRange(id);
      if (r1 - r0 < 4) continue;
      const q = nav.at(id, (r0 + r1) / 2, 0);
      if (hyp(q.x - px, q.z - pz) - (r1 - r0) / 2 < SPAWN_MAX + 30) {
        nearIds.push(id);
        nearW.push((sum += (r1 - r0) * DISTRICT_W[edges[id].district] * draw[id]));
      }
    }
  }
  function bubbleSpot(minD: number): Spot | null {
    if (!nearIds.length) return null;
    const sp = hyp(player.vx, player.vz);
    const sum = nearW[nearW.length - 1];
    for (let k = 0; k < 14; k++) {
      const r = rand() * sum;
      let lo = 0;
      let hi = nearW.length - 1;
      while (lo < hi) {
        const mid = (lo + hi) >> 1;
        if (nearW[mid] < r) lo = mid + 1;
        else hi = mid;
      }
      const id = nearIds[lo];
      const [r0, r1] = nav.sRange(id);
      const s = r0 + 1 + rand() * (r1 - r0 - 2);
      const q = nav.at(id, s, 0);
      const dx = q.x - px;
      const dz = q.z - pz;
      const d = hyp(dx, dz);
      if (d < minD || d > SPAWN_MAX) continue;
      // Driving: mostly fill ahead, where the player is about to look; behind is left to thin out.
      if (sp > AHEAD_MIN_SPEED && (dx * player.vx + dz * player.vz) / (d * sp) < -0.2 && rand() < 0.8) continue;
      const side: Side = rand() < 0.5 ? 1 : -1;
      if (nav.island(id, side) < 0) continue; // no sidewalk there
      return { edge: id, side, s };
    }
    return null;
  }
  const inRange = (sp: Spot, p: Ped, lo: number, hi: number) => {
    const q = nav.at(sp.edge, sp.s, 0);
    const d = hyp(q.x - p.x, q.z - p.z);
    return d >= lo && d <= hi && nav.island(sp.edge, sp.side) === nav.island(p.edge, p.side); // else no zebra leads there
  };
  // Every shop one can walk to, worked out once per layout: doing it for ~400 shops per goal showed up as a frame spike.
  type Shop = Spot & { x: number; z: number; isl: number };
  let shops: Shop[] | null = null;
  const listShops = (): Shop[] =>
    [...graph.places.filter((pl) => pl.kind === 'shop' && nav.ok[pl.edge]).map((pl) => ({ edge: pl.edge, side: pl.side, s: pl.t * edges[pl.edge].length })), ...shopSpots].map((sp) => {
      const q = nav.at(sp.edge, sp.s, 0);
      return { ...sp, x: q.x, z: q.z, isl: nav.island(sp.edge, sp.side) };
    });

  function pickGoal(p: Ped) {
    const per = PERSONA[p.arch];
    const dg = DISTRICT_GOALS[edges[p.edge].district];
    const goals: Partial<Record<GoalKind, number>> = {};
    for (const k of Object.keys(per.goals) as GoalKind[]) goals[k] = per.goals[k]! * (dg[k] ?? 1);
    const isl = nav.island(p.edge, p.side);
    for (let tries = 0; tries < 6 && isl >= 0; tries++) {
      const g = weighted(goals);
      let sp: Spot | null = null;
      let off = 2.05;
      if (g === 'shop') {
        const c = (shops ??= listShops()).filter((sh) => {
          const d = hyp(sh.x - p.x, sh.z - p.z);
          return sh.isl === isl && d >= 15 && d <= 170;
        });
        // the bazaar lane's shops pull harder
        const sh = c.length ? (rand() < 0.5 ? c.find((x) => x.edge === carsiMain) ?? pick(c) : pick(c)) : null;
        if (sh) {
          const [r0, r1] = nav.sRange(sh.edge);
          sp = { edge: sh.edge, side: sh.side, s: Math.min(Math.max(sh.s + (rand() - 0.5) * 3, r0 + 1), r1 - 1) };
        }
      } else if (g === 'stall') {
        const c = stalls.filter((st) => inRange(st, p, 10, 160));
        if (c.length) sp = { ...pick(c) };
        off = 2.0;
      } else if (g === 'bus') {
        const c = busStops.filter((st) => inRange(st, p, 15, 180));
        if (c.length) {
          const b = pick(c);
          sp = { ...b, s: b.s + (rand() - 0.5) * 4 };
        }
        off = 0.7 + rand() * 0.5;
      } else if (g === 'tea') {
        const c = seats.map((st, i) => [st, i] as const).filter(([st]) => st.taken < 0 && inRange(st, p, 10, 150));
        if (c.length) {
          const [st, i] = pick(c);
          st.taken = p.id;
          p.seat = i;
          sp = { edge: st.edge, side: st.side, s: st.s };
          off = Math.min(st.off, nav.wallOff(st.edge, st.side, st.s));
        }
      } else if (g === 'simit') {
        const c = carts.map((ct, i) => [ct, i] as const).filter(([ct]) => ct.vendor >= 0 && ct.queue.length < QUEUE_MAX && inRange(ct, p, 8, 160));
        if (c.length) {
          const [ct, i] = pick(c);
          p.cart = i;
          ct.queue.push(p.id);
          sp = { edge: ct.edge, side: ct.side, s: ct.s };
          off = queueOff(ct);
        }
      } else if (g === 'chat') {
        let ci = chats.findIndex((c) => c.open && c.members.length < 3 && inRange(c, p, 6, 130));
        if (ci < 0) {
          const s0 = randomSpot(15, 110, p.x, p.z, isl);
          const c0 = s0 && clearSpot(s0, CHAT_OFF, CHAT_R + 0.3);
          if (s0 && c0 && Math.abs(c0.off - CHAT_OFF) < 0.45) {
            s0.s = c0.s;
            chats.push({ ...s0, members: [], endT: time + rr([18, 45]), open: true });
            ci = chats.length - 1;
          }
        }
        if (ci >= 0) {
          chats[ci].members.push(p.id);
          p.chat = ci;
          sp = { edge: chats[ci].edge, side: chats[ci].side, s: chats[ci].s };
          off = CHAT_OFF;
        }
      } else if (g === 'home') {
        sp = randomSpot(70, 220, p.x, p.z, isl);
      } else if (g === 'vend') {
        sp = randomSpot(50, 160, p.x, p.z, isl);
        off = 1.0;
      } else {
        sp = randomSpot(20, 140, p.x, p.z, isl);
      }
      if (!sp) continue;
      // past the corners the walking line leaves the sidewalk
      const [r0, r1] = nav.sRange(sp.edge);
      sp.s = Math.min(Math.max(sp.s, r0 + 0.5), r1 - 0.5);
      const legs = nav.route({ edge: p.edge, side: p.side, s: p.s }, sp);
      if (!legs) {
        stats.routeFails++;
        leaveGroups(p);
        continue;
      }
      p.goal = g;
      p.goalSpot = sp;
      p.legs = legs;
      p.li = 0;
      p.mode = 'nav';
      p.homeOff = Math.min(BAND[1], Math.max(BAND[0], WALK_OFF + (rand() - 0.5) * 0.9));
      p.goalOff = off;
      startLeg(p);
      return;
    }
    // Nothing reachable: stand about here for a bit.
    p.goal = 'door';
    p.legs = [];
    p.mode = 'dwell';
    p.dwellT = 0;
    p.dwellMax = 8;
    p.tx = p.bx;
    p.tz = p.bz;
  }

  // Nearest point to (s, off) with no map prop within r (searching ±4 m along and across the sidewalk).
  function clearSpot(sp: Spot, off: number, r: number): { s: number; off: number } | null {
    const obs = nav.obstacles(sp.edge, sp.side);
    const [r0, r1] = nav.sRange(sp.edge);
    const wall = nav.wallOff(sp.edge, sp.side, sp.s);
    for (let k = 0; k < 17; k++) {
      const ds = (k % 2 ? 1 : -1) * Math.ceil(k / 2) * 0.5;
      const s = Math.min(Math.max(sp.s + ds, r0 + 0.5), r1 - 0.5);
      for (const o of [off, off - 0.4, off + 0.4, off - 0.8]) {
        const oo = Math.min(Math.max(o, BAND[0] - 0.3), wall);
        if (!obs.some((q) => Math.abs(q.s - s) < q.r + r && Math.abs(q.off - oo) < q.r + r)) return { s, off: oo };
      }
    }
    return null;
  }
  const queueOff = (c: Cart) => Math.min(c.off + 0.85, nav.wallOff(c.edge, c.side, c.s));

  function leaveGroups(p: Ped) {
    if (p.seat >= 0) {
      seats[p.seat].taken = -1;
      p.seat = -1;
    }
    if (p.chat >= 0) {
      const c = chats[p.chat];
      if (c) c.members = c.members.filter((m) => m !== p.id);
      p.chat = -1;
    }
    if (p.cart >= 0) {
      const c = carts[p.cart];
      c.queue = c.queue.filter((m) => m !== p.id);
      p.cart = -1;
    }
  }

  // ---------- legs ----------
  function startLeg(p: Ped) {
    const l = p.legs[p.li];
    if (!l) return arrive(p);
    p.lt = 0;
    if (l.kind === 'side') {
      p.edge = l.edge;
      p.side = l.side;
      p.s = l.s0;
      p.dir = Math.sign(l.s1 - l.s0) || 1;
    } else if (l.kind === 'line') {
      l.pts[0] = [p.bx, p.bz]; // from where the ped actually is (its own lane on the sidewalk)
    } else {
      p.edge = l.edge;
      p.side = l.from;
      p.s = l.s;
      curbSlot(p, l);
      p.crossState = 0;
      p.crossBack = false;
      p.crossWait = 0;
      p.hurry = false;
    }
  }
  // Several people waiting at one crossing stand side by side (then a row back), not in one spot, all within the
  // zebra's stripes.
  const CURB_SLOTS: [number, number][] = [];
  for (let row = 0; row < 4; row++) for (const k of [0, 1, -1, 2, -2, 3, -3]) CURB_SLOTS.push([k * 0.75 + (row % 2) * 0.375, row]);
  function curbSlot(p: Ped, l: Extract<Leg, { kind: 'cross' }>) {
    const [r0, r1] = nav.sRange(l.edge);
    // where everyone already waiting (or stepping up) at any crossing on this corner stands
    const taken: number[] = [];
    for (const o of peds) {
      if (o === p || !o.active || o.mode !== 'nav' || (o.crossState === 2 && o.leadT <= 0)) continue;
      const ol = o.legs[o.li];
      if (ol?.kind !== 'cross') continue;
      const q = nav.at(ol.edge, ol.s + o.crossDs, nav.lat(ol.edge, ol.from, CURB_WAIT_OFF + o.crossRow * 0.7));
      if ((q.x - p.x) ** 2 + (q.z - p.z) ** 2 < 8 * 8) taken.push(q.x, q.z);
    }
    for (const [ds, row] of CURB_SLOTS) {
      const s = l.s + ds;
      if (Math.abs(ds) > ZEBRA_SLOT || s < r0 + 0.3 || s > r1 - 0.3) continue;
      const q = nav.at(l.edge, s, nav.lat(l.edge, l.from, CURB_WAIT_OFF + row * 0.7));
      let free = true;
      for (let i = 0; i < taken.length && free; i += 2) free = (taken[i] - q.x) ** 2 + (taken[i + 1] - q.z) ** 2 > SEP_R * SEP_R;
      if (free) {
        p.crossDs = ds;
        p.crossRow = row;
        return;
      }
    }
    p.crossDs = 0;
    p.crossRow = 1;
  }
  function nextLeg(p: Ped) {
    p.li++;
    startLeg(p);
  }

  function arrive(p: Ped) {
    p.mode = 'dwell';
    p.dwellT = 0;
    const g = p.goal;
    const sp = p.goalSpot;
    if (g === 'shop' || g === 'stall' || g === 'door' || g === 'home') p.goalOff = nav.wallOff(sp.edge, sp.side, sp.s) - 0.05;
    if (g !== 'simit' && g !== 'tea' && g !== 'chat') {
      // a free slot: clear of props, and of anyone already standing at this shop / stall / stop
      const s0 = sp.s;
      for (const ds of DWELL_SLOTS) {
        const c = clearSpot({ ...sp, s: s0 + ds }, p.goalOff, PED_R);
        if (!c) continue;
        const q = spotPoint({ ...sp, s: c.s }, c.off);
        if (peds.some((o) => o !== p && o.active && o.mode === 'dwell' && (o.tx - q.x) ** 2 + (o.tz - q.z) ** 2 < SEP_R * SEP_R)) continue;
        sp.s = c.s;
        p.goalOff = c.off;
        break;
      }
    }
    const q = spotPoint(sp, p.goalOff);
    p.tx = q.x;
    p.tz = q.z;
    const facade = Math.atan2(-p.goalSpot.side * q.dirZ, p.goalSpot.side * q.dirX); // facing the buildings
    p.tyaw = g === 'bus' ? wrap(facade + Math.PI) : facade;
    p.dwellMax = g === 'shop' || g === 'stall' ? rr([6, 15]) : g === 'bus' ? rr([20, 50]) : g === 'vend' ? rr([6, 12]) : g === 'door' || g === 'home' ? rr(edges[sp.edge].district === 'mahalle' ? [20, 50] : [10, 25]) : g === 'tea' ? rr([30, 90]) : 999;
    if (p.seat >= 0) {
      // the sit clip puts the hips ~0.4 m behind the feet: stand that far in front of the stool
      const st = seats[p.seat];
      p.tx = st.x + Math.sin(st.yaw) * SIT_FWD;
      p.tz = st.z + Math.cos(st.yaw) * SIT_FWD;
      p.tyaw = st.yaw;
    }
    if (g === 'vend') bark('simit', p);
  }

  // ---------- spawning ----------
  function cast(d: DistrictId): Archetype {
    const w = { ...CAST[d] };
    if (clock < 0.15 || clock > 0.75) {
      w.business = (w.business ?? 0) * 2;
      w.genc_m = (w.genc_m ?? 0) * 1.5;
      w.genc_f = (w.genc_f ?? 0) * 1.5;
    }
    return weighted(w);
  }

  function activate(p: Ped, sp: Spot, arch: Archetype, kid: boolean, withGoal = true, off?: number) {
    const per = PERSONA[arch];
    p.active = true;
    p.gen++;
    p.arch = arch;
    p.kid = kid;
    p.leader = -1;
    p.follower = -1;
    p.rand = rand();
    p.speed = rr(per.speed);
    p.walkClip = pick(per.walk);
    p.margin = per.margin * (0.8 + rand() * 0.5);
    p.edge = sp.edge;
    p.side = sp.side;
    p.s = sp.s;
    p.homeOff = Math.min(BAND[1], Math.max(BAND[0], WALK_OFF + (rand() - 0.5) * 0.9));
    p.off = p.offGoal = off ?? p.homeOff;
    const q = spotPoint(sp, p.off);
    p.bx = p.x = q.x;
    p.bz = p.z = q.z;
    p.by = q.y + CURB;
    p.yaw = rand() * 6.28;
    p.ox = p.oz = p.air = p.vy = p.pitch = p.roll = 0;
    p.react = 'none';
    p.hitCd = 0;
    p.chat = p.cart = p.seat = -1;
    p.clip = p.prev = 'idle';
    p.ct = rand() * 3;
    p.fade = 1;
    p.unseenT = 0;
    p.stuckT = 0;
    p.handT = 0;
    p.seen = false;
    p.legs = [];
    p.mode = 'nav';
    freshS7(p);
    if (withGoal) pickGoal(p);
  }
  function freshS7(p: Ped) {
    p.focus = p.cue = p.zone = p.zspot = p.zslot = p.zseat = p.post = -1;
    p.hornT = p.stopV = p.nearT = 0;
    p.glare = p.zwalk = false;
  }

  function freeSlot(vendor = false) {
    let n = 0;
    for (const p of peds) if (p.active && p.vendor < 0 && p.mode !== 'fixed') n++;
    if (!vendor && n >= opt.pool) return null; // the extra slots are the simitçis'
    for (const p of peds) if (!p.active) return p;
    return null;
  }

  function trySpawn(fill: boolean) {
    const p = freeSlot();
    if (!p) return false;
    for (let k = 0; k < 10; k++) {
      const sp = bubbleSpot(fill ? RESET_MIN : SPAWN_MIN);
      if (!sp) continue;
      const c = clearSpot(sp, WALK_OFF, PED_R);
      if (!c) continue;
      sp.s = c.s;
      const q = spotPoint(sp, c.off);
      if (!fill && seenAt(q.x, q.y + CURB, q.z)) continue;
      if (peds.some((o) => o.active && Math.abs(o.x - q.x) < 2.5 && Math.abs(o.z - q.z) < 2.5)) continue;
      const arch = cast(edges[sp.edge].district);
      activate(p, sp, arch, false, true, c.off);
      stats.spawns++;
      if (fill) stats.resetFills++;
      if ((arch === 'teyze' || arch === 'kadin') && rand() < KID_CHANCE) {
        const k2 = freeSlot();
        if (k2) {
          activate(k2, sp, 'genc_m', true, false, c.off);
          k2.leader = p.id;
          p.follower = k2.id;
          stats.spawns++;
        }
      }
      return true;
    }
    return false;
  }

  function deactivate(p: Ped) {
    leaveGroups(p);
    if (p.mode === 'fixed') {
      if (p.plaza >= 0) plazaSeats[p.plaza].taken = -1;
      else counters[-2 - p.plaza].waiter = -1;
      p.plaza = -1;
      p.mode = 'dwell';
    }
    if (p.vendor >= 0) {
      carts[p.vendor].vendor = -1;
      p.vendor = -1;
    }
    if (p.mode === 'zone') {
      zoneRelease(p);
      p.mode = 'dwell';
    }
    if (p.post >= 0) {
      posts[p.post].taken = -1;
      p.post = -1;
    }
    p.active = false;
    if (p.follower >= 0) {
      const k = peds[p.follower];
      if (k.active && k.leader === p.id) {
        k.leader = -1;
        pickGoal(k);
      }
    }
    p.follower = -1;
    stats.despawns++;
  }

  function seenAt(x: number, y: number, z: number) {
    const d2 = (x - px) ** 2 + (z - pz) ** 2;
    if (d2 < NEAR_SEEN * NEAR_SEEN) return true;
    if ((x - view.camX) ** 2 + (z - view.camZ) ** 2 > VIEW_FAR * VIEW_FAR) return false;
    return view.visible(x, y + 0.9, z, 1.1) && nav.lineOfSight(view.camX, view.camZ, x, z);
  }

  // A simitçi at cart c (spawned like anyone else: only out of sight, or at a scene cut).
  function spawnVendor(ci: number, fill: boolean) {
    const c = carts[ci];
    const p = freeSlot(true);
    if (!p) return false;
    const sv = Math.min(c.s + 1.25, edges[c.edge].length);
    const at = nav.at(c.edge, sv, nav.lat(c.edge, c.side, c.off));
    const q = { x: at.x, y: at.y, z: at.z, dirX: at.dirX, dirZ: at.dirZ }; // nav.at's result is shared
    if (!fill && seenAt(q.x, q.y + CURB, q.z)) return false;
    activate(p, { edge: c.edge, side: c.side, s: sv }, 'simitci', false, false);
    p.vendor = ci;
    c.vendor = p.id;
    p.off = c.off;
    p.x = p.bx = p.tx = q.x;
    p.z = p.bz = p.tz = q.z;
    p.mode = 'dwell';
    p.goal = 'simit';
    p.dwellMax = Infinity;
    p.tyaw = Math.atan2(-q.dirX, -q.dirZ); // looking down the queue
    p.yaw = p.tyaw;
    stats.spawns++;
    return true;
  }

  // ---------- crowd zones ----------
  // Zone people live inside the outline: they stand in small groups at the idle spots (talking, on the phone), sit
  // on the seats, and walk short straight legs between spots with pauses. Spawned and removed only out of sight.
  const zc = { x: 0, y: 0, z: 0, spot: -1, slot: -1, seat: -1, dwell: 0 };
  function zoneRelease(p: Ped) {
    const z = zones[p.zone];
    if (!z) return;
    if (p.zspot >= 0 && z.slots[p.zspot * z.cap + p.zslot] === p.id) z.slots[p.zspot * z.cap + p.zslot] = -1;
    if (p.zseat >= 0 && z.seatBy[p.zseat] === p.id) z.seatBy[p.zseat] = -1;
    p.zspot = p.zslot = p.zseat = -1;
  }
  const spotCount = (z: Zone, i: number) => {
    let n = 0;
    for (let k = 0; k < z.cap; k++) if (z.slots[i * z.cap + k] >= 0) n++;
    return n;
  };
  function crowdedAt(x: number, z: number, r: number) {
    for (const o of peds) if (o.active && Math.abs(o.x - x) < r && Math.abs(o.z - z) < r) return true;
    return false;
  }
  // Somewhere for `arch` to be in zone zi (written to zc, nothing claimed yet). walk: reachable in a straight line
  // from (fx, fz) inside the outline. Oltacıs only at the iskele's idle spots, which are theirs alone.
  function zonePick(zi: number, arch: Archetype, fx: number, fz: number, walk: boolean, curSpot: number) {
    const z = zones[zi];
    const fisher = z.kind === 'iskele';
    const sitter = arch !== 'esnaf' && arch !== 'oltaci' && arch !== 'simitci';
    for (let k = 0; k < 8; k++) {
      zc.spot = zc.slot = zc.seat = -1;
      const r = rand();
      if (arch === 'oltaci' || (!fisher && r < 0.6 && z.idle.length)) {
        if (!z.idle.length) return false;
        const i = Math.floor(rand() * z.idle.length);
        if (i === curSpot && z.idle.length > 1) continue;
        let slot = -1;
        for (let q = 0; q < z.cap && slot < 0; q++) if (z.slots[i * z.cap + q] < 0) slot = q;
        if (slot < 0) continue;
        const sp = z.idle[i];
        const a = slot * 2.094 + i * 1.3;
        const rad = z.cap > 1 ? 0.6 : 0;
        [zc.x, zc.y, zc.z, zc.spot, zc.slot] = [sp.x + Math.sin(a) * rad, sp.y, sp.z + Math.cos(a) * rad, i, slot];
        if (nav.roadDepth(zc.x, zc.z) > -PED_R) continue;
        zc.dwell = arch === 'oltaci' ? rr([90, 240]) : arch === 'esnaf' ? rr([60, 180]) : z.kind === 'durak' ? rr([25, 60]) : arch === 'taraftar' ? rr([15, 40]) : rr([10, 30]);
      } else if (sitter && r < 0.8 && z.seats.length) {
        const i = Math.floor(rand() * z.seats.length);
        if (z.seatBy[i] >= 0) continue;
        const st = z.seats[i];
        [zc.x, zc.y, zc.z, zc.seat, zc.dwell] = [st.x, st.y, st.z, i, rr([30, 90])];
      } else {
        let ok = false;
        for (let t = 0; t < 16 && !ok; t++) {
          zc.x = z.x0 + rand() * (z.x1 - z.x0);
          zc.z = z.z0 + rand() * (z.z1 - z.z0);
          ok = zoneFree(z, zc.x, zc.z) && !crowdedAt(zc.x, zc.z, 0.7);
        }
        if (!ok) continue;
        // ground height: the nearest idle spot's
        let bd = Infinity;
        zc.y = z.y;
        for (const sp of z.idle) if (hyp(sp.x - zc.x, sp.z - zc.z) < bd) [bd, zc.y] = [hyp(sp.x - zc.x, sp.z - zc.z), sp.y];
        zc.dwell = rr([3, 7]);
      }
      if (walk && !segOk(z, fx, fz, zc.x, zc.z)) continue;
      return true;
    }
    return false;
  }
  function zoneClaim(p: Ped) {
    const z = zones[p.zone];
    p.zspot = zc.spot;
    p.zslot = zc.slot;
    p.zseat = zc.seat;
    if (zc.spot >= 0) z.slots[zc.spot * z.cap + zc.slot] = p.id;
    if (zc.seat >= 0) z.seatBy[zc.seat] = p.id;
    p.tx = zc.x;
    p.tz = zc.z;
    p.ty = zc.y;
    p.dwellT = 0;
    p.dwellMax = zc.dwell;
    p.tyaw = zc.seat >= 0 ? z.seats[zc.seat].yaw : p.rand * 6.28;
  }
  function zoneCast(z: Zone): Archetype {
    if (z.kind === 'iskele') {
      // the pier edge's fishermen first, while there's room for them
      if (z.slots.includes(-1) && rand() < 0.6) return 'oltaci';
    }
    return weighted(ZONE_CAST[z.kind]);
  }
  function trySpawnZone(zi: number, fill: boolean) {
    const p = freeSlot();
    if (!p) return false;
    const z = zones[zi];
    for (let k = 0; k < 4; k++) {
      const arch = zoneCast(z);
      if (!zonePick(zi, arch, 0, 0, false, -1)) continue;
      if (!fill && zoneSeen(z, zc.x, zc.y, zc.z)) continue;
      if (zc.spot < 0 && zc.seat < 0 && crowdedAt(zc.x, zc.z, 1.2)) continue;
      const per = PERSONA[arch];
      p.active = true;
      p.gen++;
      p.arch = arch;
      p.kid = false;
      p.leader = p.follower = p.vendor = -1;
      p.rand = rand();
      p.speed = rr(per.speed) * 0.85; // strolling
      p.walkClip = pick(per.walk);
      p.margin = per.margin;
      p.ox = p.oz = p.air = p.vy = p.vx = p.vz = p.pitch = p.roll = 0;
      p.react = 'none';
      p.hitCd = 0;
      p.chat = p.cart = p.seat = p.plaza = -1;
      p.clip = p.prev = 'idle';
      p.ct = rand() * 3;
      p.fade = 1;
      p.unseenT = p.stuckT = p.handT = 0;
      p.seen = false;
      p.legs = [];
      p.li = 0;
      p.moving = 0;
      p.dir = 1;
      freshS7(p);
      p.mode = 'zone';
      p.zone = zi;
      zoneClaim(p);
      p.bx = p.x = zc.x;
      p.bz = p.z = zc.z;
      p.by = p.y = zc.y;
      p.dwellT = rand() * p.dwellMax * 0.7; // caught mid-dwell
      p.edge = zoneEdge(z, zc.x, zc.z);
      zoneTrack(p);
      p.yaw = zoneYaw(p);
      z.n++;
      stats.spawns++;
      return true;
    }
    return false;
  }
  // seenAt, but the line-of-sight grid doesn't know every square as open ground: from a camera at or near the
  // zone, anything in the frustum counts as seen.
  function zoneSeen(z: Zone, x: number, y: number, zz: number) {
    if (seenAt(x, y, zz)) return true;
    const M = 40;
    return view.camX > z.x0 - M && view.camX < z.x1 + M && view.camZ > z.z0 - M && view.camZ < z.z1 + M && view.visible(x, y + 0.9, zz, 1.1);
  }
  // The zone ped's place relative to its reference street (threat / offAt / claims work off p.edge).
  function zoneTrack(p: Ped) {
    const pr = nav.project(p.edge, p.bx, p.bz);
    p.side = pr.lat >= 0 ? 1 : -1;
    p.s = pr.s;
    p.off = Math.abs(pr.lat) - edges[p.edge].width / 2;
  }
  function zoneYaw(p: Ped) {
    const z = zones[p.zone];
    if (p.zspot < 0) return p.tyaw;
    const sp = z.idle[p.zspot];
    // a group faces its middle; someone alone faces the water / the street / their own way
    return spotCount(z, p.zspot) >= 2 ? Math.atan2(sp.x - p.bx, sp.z - p.bz) : sp.yaw;
  }
  function stepZone(p: Ped, dt: number) {
    if (p.zwalk) {
      const dx = p.tx - p.bx, dz = p.tz - p.bz;
      const d = hyp(dx, dz);
      const st = Math.min(d, p.speed * dt);
      if (d > 1e-4) setBase(p, p.bx + (dx / d) * st, p.by + (p.ty - p.by) * (st / d), p.bz + (dz / d) * st);
      p.moving = st / dt;
      if (d - st < 0.03) {
        p.zwalk = false;
        p.dwellT = 0;
      }
    } else {
      p.moving = 0;
      p.dwellT += dt;
      if (p.react === 'none') p.yaw = turnTo(p.yaw, zoneYaw(p), dt);
      if (p.dwellT > p.dwellMax) {
        const cur = p.zspot;
        const curSlot = p.zslot;
        const z = zones[p.zone];
        zoneRelease(p);
        if (zonePick(p.zone, p.arch, p.bx, p.bz, true, cur)) {
          zoneClaim(p);
          p.zwalk = true;
          p.edge = zoneEdge(z, p.tx, p.tz);
        } else {
          // nowhere to go from here: stay a little longer (keeping the spot if it is still free)
          const keep = cur >= 0 && z.slots[cur * z.cap + curSlot] < 0;
          [zc.spot, zc.slot, zc.seat] = keep ? [cur, curSlot, -1] : [-1, -1, -1];
          [zc.x, zc.y, zc.z, zc.dwell] = [p.bx, p.by, p.bz, rr([4, 8])];
          zoneClaim(p);
          if (!keep) p.tyaw = p.yaw;
        }
      }
    }
    zoneTrack(p);
  }
  // Which zones are near and how many people each should hold (density-weighted share of the budget).
  function zonesTick() {
    let sumD = 0;
    for (const z of zones) {
      const dx = Math.max(z.x0 - px, 0, px - z.x1), dz = Math.max(z.z0 - pz, 0, pz - z.z1);
      z.near = hyp(dx, dz) < ZONE_NEAR;
      if (z.near) sumD += z.density;
    }
    const total = ZONE_SHARE * opt.base * Math.min(1, sumD / 2.5) * Math.min(1, density) * rush(clock);
    zoneWantSum = 0;
    for (const z of zones) {
      const cap = Math.max(ZONE_MIN, Math.round(opt.base * ZONE_CAP));
      z.want = z.near ? Math.min(z.slots.length + z.seats.length + z.walkers, cap, Math.round((total * z.density) / sumD)) : 0;
      zoneWantSum += z.want;
    }
  }

  // An esnaf out at his shop door near the player (spawned out of sight, from the street budget).
  function esnafTick(fill: boolean) {
    let n = 0;
    for (const p of peds) if (p.active && p.post >= 0) n++;
    if (n >= ESNAF_MAX) return;
    let best = -1;
    let bd = SPAWN_MAX;
    posts.forEach((po, i) => {
      if (po.taken >= 0 || !nav.ok[po.edge]) return;
      const q = spotPoint(po, po.off);
      const d = hyp(q.x - px, q.z - pz);
      if (d < bd && (fill || d > SPAWN_MIN) && (fill || !seenAt(q.x, q.y + CURB, q.z))) [best, bd] = [i, d];
    });
    if (best < 0) return;
    const p = freeSlot();
    if (!p) return;
    const po = posts[best];
    activate(p, po, 'esnaf', false, false, po.off);
    p.post = best;
    po.taken = p.id;
    p.mode = 'dwell';
    p.goal = 'post';
    p.goalSpot = { edge: po.edge, side: po.side, s: po.s };
    p.tx = p.bx;
    p.tz = p.bz;
    p.tyaw = p.yaw = po.yaw;
    p.dwellT = 0;
    p.dwellMax = Infinity;
    stats.spawns++;
  }

  // ---------- gap acceptance ----------
  // Time window [t0, t1] a car occupies the corridor ±R along the street around arc length s of edge e.
  function carWindow(c: { x: number; z: number; vx: number; vz: number; halfL: number }, e: number, s: number, R: number, out: number[], turnR = TURN_IN_R) {
    const q = nav.at(e, s, 0);
    const ux = q.dirX, uz = q.dirZ;
    const dx = c.x - q.x, dz = c.z - q.z;
    const a = dx * ux + dz * uz;
    const l = dx * uz - dz * ux;
    const r = R + c.halfL + 0.6;
    if (Math.abs(l) > edges[e].width / 2 + 3) {
      // Not on this street (yet): a car turning in from the junction still counts while it closes in on us.
      const d = hyp(dx, dz);
      const sp = hyp(c.vx, c.vz);
      const closing = -(dx * c.vx + dz * c.vz) / (d || 1);
      if (d > turnR || sp < 0.3 || closing < 0.3 * sp) return false;
      out[0] = Math.max(0, (d - r) / sp);
      out[1] = (d + r) / sp;
      out[2] = Math.max(0, d - r);
      out[3] = sp;
      return true;
    }
    const va = c.vx * ux + c.vz * uz;
    if (Math.abs(va) < 0.3) {
      if (Math.abs(a) > r) return false;
      out[0] = 0;
      out[1] = Infinity;
      return true;
    }
    const t0 = (-r - a) / va;
    const t1 = (r - a) / va;
    out[0] = Math.min(t0, t1);
    out[1] = Math.max(t0, t1);
    if (out[1] < 0) return false;
    out[2] = Math.max(0, Math.abs(a) - r); // distance to the corridor
    out[3] = Math.abs(va);
    return true;
  }
  const win = [0, 0, 0, 0];
  const playerCar = { x: 0, z: 0, vx: 0, vz: 0, halfL: 2.25 };
  // Reused result (no closure or object per waiting ped per frame): read it before the next gapOk call.
  const gap = { ok: false, trusting: false };
  function gapCheck(c: { x: number; z: number; vx: number; vz: number; halfL: number }, decel: number, e: number, s: number, need: number, brakeTrust: boolean, turnR = TURN_IN_R) {
    if (!carWindow(c, e, s, CROSS_HALF, win, turnR)) return true;
    if (win[0] > need) return true;
    if (brakeTrust && win[0] > 0.8 && win[3] > 1 && (win[3] * win[3]) / (2 * decel) < win[2] - 2) {
      gap.trusting = true;
      return true;
    }
    return false;
  }
  // Can a ped who needs `need` seconds go now? brakeTrust: also if every car still has room to stop. strict (the
  // decision to step off): the player's car gets at least PLAYER_GAP and is never trusted to brake.
  function gapOk(e: number, s: number, need: number, brakeTrust: boolean, strict = false): { readonly ok: boolean; readonly trusting: boolean } {
    gap.trusting = false;
    gap.ok = false;
    playerCar.x = player.x;
    playerCar.z = player.z;
    playerCar.vx = player.vx;
    playerCar.vz = player.vz;
    const pOk = strict
      ? gapCheck(playerCar, PLAYER_DECEL, e, s, Math.max(need, PLAYER_GAP), false, Math.max(TURN_IN_R, hyp(player.vx, player.vz) * PLAYER_GAP + 5))
      : gapCheck(playerCar, PLAYER_DECEL, e, s, need, brakeTrust);
    if (!pOk) return gap;
    for (const c of ai) if (!gapCheck(c, AI_DECEL, e, s, need, brakeTrust)) return gap;
    gap.ok = true;
    return gap;
  }

  // ---------- reactions ----------
  // Lateral (m from the curb, + into the sidewalk) of world point (x, z) relative to the ped's street.
  // Mid-crossing the ped's street is the one being crossed (p.side already flips with the half it is on);
  // p.edge is still the sidewalk it came from.
  const crossingLeg = (p: Ped) => {
    const l = p.legs[p.li];
    return p.mode === 'nav' && l?.kind === 'cross' && p.crossState === 2 ? l : null;
  };
  // Reused result: read it before the next offAt call.
  const offOut = { off: 0, s: 0, lat: 0 };
  function offAt(p: Ped, x: number, z: number): Readonly<typeof offOut> {
    const edge = crossingLeg(p)?.edge ?? p.edge;
    const pr = nav.project(edge, x, z);
    offOut.off = pr.lat * p.side - edges[edge].width / 2;
    offOut.s = pr.s;
    offOut.lat = pr.lat;
    return offOut;
  }
  // Pull a target point back inside [−roadMax, SIDEWALK_MAX] off the ped's curb. Past either end of the street
  // (a junction, a corner leg) there is no sidewalk line to clamp to: projecting there snapped people metres away.
  function clampTarget(p: Ped, x: number, z: number, roadMax: number) {
    if (p.mode === 'zone') return [x, z]; // open ground (square, pier): nothing to clamp to
    const cl = crossingLeg(p);
    const edge = cl?.edge ?? p.edge;
    if (cl) roadMax = Math.max(roadMax, edges[edge].width / 2 + 0.5);
    const o = offAt(p, x, z);
    if (o.s < 0 || o.s > edges[edge].length) return [x, z];
    const lim = Math.min(Math.max(o.off, -roadMax), SIDEWALK_MAX);
    if (lim === o.off) return [x, z];
    const q = nav.at(edge, o.s, nav.lat(edge, p.side, lim));
    return [q.x, q.z];
  }
  const upright = (p: Ped) => p.react === 'none' || p.react === 'look' || p.react === 'angry' || p.react === 'scatter' || p.react === 'gather' || p.react === 'film' || p.react === 'argue';

  // Offset target (x, z) for a reaction, never further than `max` from where the ped stands.
  function reachTo(p: Ped, x: number, z: number, max: number) {
    [x, z] = offRoad(p, x, z);
    const dx = x - p.x, dz = z - p.z;
    const d = hyp(dx, dz);
    const k = d > max ? max / d : 1;
    p.toX = p.ox + dx * k;
    p.toZ = p.oz + dz * k;
  }

  function startReact(p: Ped, r: React, dur: number) {
    p.react = r;
    p.rt = 0;
    p.reactDur = dur;
    p.fromX = p.ox;
    p.fromZ = p.oz;
  }

  // A reaction target kept off the carriageway, the straight walk there too: cut short where it would first step
  // off the kerb (someone knocked down across the street is watched from this side). Nobody steps into the street,
  // not even someone out on a crossing (they make for the curb in stepNav instead).
  function offRoad(p: Ped, x: number, z: number): [number, number] {
    const n = Math.max(1, Math.ceil(hyp(x - p.x, z - p.z) / 0.5));
    let k = 0;
    while (k < n && nav.roadDepth(p.x + ((x - p.x) * (k + 1)) / n, p.z + ((z - p.z) * (k + 1)) / n) <= ROAD_OK) k++;
    return k === n ? [x, z] : [p.x + ((x - p.x) * k) / n, p.z + ((z - p.z) * k) / n];
  }
  // Metres a crossing of edge e takes this ped: from its curb slot to the far walking line.
  const crossLen = (p: Ped, e: number) => edges[e].width + CURB_WAIT_OFF + p.crossRow * 0.7 + WALK_OFF;

  function threat(p: Ped, c: { x: number; z: number; vx: number; vz: number; heading: number; halfL: number; halfW: number }, isPlayer: boolean) {
    const sp = hyp(c.vx, c.vz);
    const rx = p.x - c.x, rz = p.z - c.z;
    const d2 = rx * rx + rz * rz;
    if (d2 > THREAT_RANGE * THREAT_RANGE) return;
    const fx = Math.sin(c.heading), fz = Math.cos(c.heading);
    // ---- hit / bump (player only; AI cars just shove) ----
    const along = rx * fx + rz * fz;
    const side = rx * fz - rz * fx;
    if (Math.abs(along) < c.halfL + HIT_PAD && Math.abs(side) < c.halfW + HIT_PAD) {
      const floored = p.react === 'down' || p.react === 'getup' || p.react === 'tumble';
      if (floored) {
        // shoved along, not run over again
        const [tx, tz] = clampTarget(p, p.x + c.vx * frameDt, p.z + c.vz * frameDt, 6);
        const dx = tx - p.x, dz = tz - p.z;
        const d = hyp(dx, dz);
        const k = d > Math.min(sp, SHOVE_MAX) * frameDt ? (Math.min(sp, SHOVE_MAX) * frameDt) / d : 1;
        p.ox += dx * k;
        p.oz += dz * k;
        return;
      }
      if (isPlayer && sp > HIT_SPEED && p.hitCd <= 0) return hit(p, c, sp);
      if (sp > BUMP_SPEED && p.react !== 'stagger') return bump(p, c, side, isPlayer);
    }
    if (sp < 0.6 || !upright(p)) return;
    if (isPlayer) closePass(p, c, sp, along, side);
    if (p.react === 'scatter') return;
    const hx = c.vx / sp, hz = c.vz / sp;
    const ahead = rx * hx + rz * hz;
    const perp = rx * hz - rz * hx;
    if (ahead < -1) return;
    const corridor = c.halfW + 1.0;
    const tta = Math.max(0, (ahead - c.halfL) / sp);
    const cl = crossingLeg(p);
    const onZebra = !!cl && p.leadT <= 0;
    // a child out in the street with its adult keeps up with them (stepFollower) rather than freeze there
    const kidOut = () => p.leader >= 0 && nav.roadDepth(p.x, p.z) > ROAD_OK;
    const mounting = isPlayer && playerOnKerb;
    const scares = onZebra || mounting || (Math.abs(perp) < c.halfW + SCARE_PAD && tta < SCARE_T);
    if (scares && Math.abs(perp) < corridor && ahead < sp * 2.6 + 4 && tta < 2.6) {
      if (onZebra) {
        // out on the zebra: run for the nearer curb (stepNav)
        if (!p.hurry) stats.scatters++;
        p.hurry = true;
        p.handT = 0;
        if (p.lt < crossLen(p, cl.edge) / 2) p.crossBack = true;
        return;
      }
      if (kidOut()) return;
      if (isPlayer || p.off < 0.5) return startle(p, c, sp, isPlayer);
    }
    if (onZebra) return;
    if (mounting && p.react === 'none' && d2 < LOOK_RANGE * LOOK_RANGE && ahead > 0 && sp > 0.8 && !kidOut()) {
      // A car creeping onto the sidewalk: stop, look, step back towards the wall.
      const [tx, tz] = clampTarget(p, p.x + (p.x - c.x) * 0.15, p.z + (p.z - c.z) * 0.15, 0);
      startReact(p, 'look', 1.2);
      reachTo(p, tx, tz, 0.6);
      stats.looks++;
      setClip(p, 'startle');
    }
  }

  // A car bearing down on someone on the pavement (or in a zone): a startled step back, towards the wall on a
  // sidewalk, else away from the car's line; never a leap, never into the street.
  function startle(p: Ped, c: PedCar, sp: number, isPlayer: boolean) {
    const hx = c.vx / sp, hz = c.vz / sp;
    const sg = Math.sign((p.x - c.x) * hz - (p.z - c.z) * hx) || 1;
    let tx = p.x + hz * sg * STEP_BACK, tz = p.z - hx * sg * STEP_BACK;
    const o = offAt(p, p.x, p.z);
    const len = edges[p.edge].length;
    if (p.mode !== 'zone' && p.legs[p.li]?.kind !== 'line' && o.s > 0.01 && o.s < len - 0.01) {
      const off = Math.max(o.off, Math.min(o.off + STEP_BACK, nav.wallOff(p.edge, p.side, o.s)));
      const q = nav.at(p.edge, o.s, nav.lat(p.edge, p.side, off));
      [tx, tz] = [q.x, q.z];
    }
    startReact(p, 'scatter', 0.7);
    reachTo(p, tx, tz, STEP_BACK);
    p.minGap = 99;
    p.carFast = isPlayer && sp > NEAR_SPEED;
    p.scared = isPlayer;
    stats.scatters++;
    setClip(p, 'startle');
    p.yaw = Math.atan2(c.x - p.x, c.z - p.z);
    if (isPlayer && offAt(p, c.x, c.z).off > -0.3) bark('grumble', p); // a car on the sidewalk
  }
  // The player's car going by close and fast: one line from whoever it passes, as its front draws level (not after).
  // Someone right in its path gets the hit line instead.
  function closePass(p: Ped, c: PedCar, sp: number, along: number, side: number) {
    if (sp < CLOSE_SPEED || time < p.nearT || p.kid || p.vendor >= 0 || (p.seat >= 0 && p.mode === 'dwell') || (p.zseat >= 0 && !p.zwalk)) return;
    const gap = Math.abs(side) - c.halfW;
    if (gap > CLOSE_GAP || gap < HIT_PAD || along < -c.halfL || along > c.halfL + sp * CLOSE_LEAD) return;
    p.nearT = time + CLOSE_CD;
    bark('hey', p, 'near');
    // Nobody stands in the car's path any more, so the near-miss bonus comes from fast close passes too.
    if (live && sp > NEAR_SPEED && gap < NEAR_GAP && nearCd <= 0) {
      events.push({ type: 'nearMiss', target: 'ped' });
      nearCd = NEAR_CD;
      stats.nearMisses++;
    }
  }

  function hit(p: Ped, c: { vx: number; vz: number; x: number; z: number }, sp: number) {
    const rx = p.x - c.x, rz = p.z - c.z;
    const d = hyp(rx, rz) || 1;
    startReact(p, 'tumble', 99);
    p.vx = c.vx * 0.55 + (rx / d) * 1.5;
    p.vz = c.vz * 0.55 + (rz / d) * 1.5;
    const fly = hyp(p.vx, p.vz);
    if (fly > FLING_MAX) {
      p.vx *= FLING_MAX / fly;
      p.vz *= FLING_MAX / fly;
    }
    p.vy = Math.min(6, 3.2 + sp * 0.15);
    p.spin = (rand() < 0.5 ? -1 : 1) * (6 + rand() * 4);
    p.hitCd = HIT_CD;
    p.scared = true;
    stats.hits++;
    setClip(p, 'dive');
    if (p.cart >= 0 || p.chat >= 0) leaveGroups(p);
    if (live) events.push({ type: 'pedHit' });
    bark('scream', p, 'hit'); // at impact; getting up is sound only
    film(p.x, p.z);
  }

  function bump(p: Ped, c: { x: number; z: number; heading: number; vx: number; vz: number }, side: number, isPlayer: boolean) {
    const fx = Math.sin(c.heading), fz = Math.cos(c.heading);
    const sg = Math.sign(side) || 1;
    const [tx, tz] = clampTarget(p, p.x + fz * sg * 1.1 + c.vx * 0.15, p.z - fx * sg * 1.1 + c.vz * 0.15, 0);
    startReact(p, 'stagger', 0.6);
    reachTo(p, tx, tz, 1.2);
    p.scared = isPlayer;
    stats.bumps++;
    setClip(p, 'startle');
  }

  function stepReact(p: Ped, dt: number) {
    p.rt += dt;
    const u = Math.min(1, p.rt / p.reactDur);
    switch (p.react) {
      case 'look': {
        const e = 1 - (1 - u) * (1 - u);
        p.ox = p.fromX + (p.toX - p.fromX) * Math.min(1, e * 2);
        p.oz = p.fromZ + (p.toZ - p.fromZ) * Math.min(1, e * 2);
        p.yaw = turnTo(p.yaw, Math.atan2(player.x - p.x, player.z - p.z), dt);
        if (u >= 1) endReact(p);
        break;
      }
      case 'scatter':
      case 'stagger': {
        const ease = 1 - (1 - u) * (1 - u);
        p.ox = p.fromX + (p.toX - p.fromX) * ease;
        p.oz = p.fromZ + (p.toZ - p.fromZ) * ease;
        trackGap(p);
        if (u >= 1) {
          if (p.scared && time > angryT && (p.carFast || rand() < ANGRY_SLOW)) {
            angryT = time + ANGRY_CD;
            faceAngry(p);
          } else if (p.scared) {
            // hands down, stays clear and watches the car go before walking on
            p.scared = p.carFast = false;
            startReact(p, 'look', ANGRY_T);
            [p.toX, p.toZ] = [p.ox, p.oz];
            setClip(p, 'idle');
          } else endReact(p);
        }
        break;
      }
      case 'tumble': {
        p.ox += p.vx * dt;
        p.oz += p.vz * dt;
        p.vy -= GRAVITY * dt;
        p.air += p.vy * dt;
        p.pitch += p.spin * dt;
        // the clamp slides the body back, never snaps it (at most the flight speed + 2 m/s this frame)
        const [cx, cz] = clampTarget(p, p.bx + p.ox, p.bz + p.oz, 6);
        const dx = cx - p.bx - p.ox, dz = cz - p.bz - p.oz;
        const d = hyp(dx, dz);
        const k = d > 0 ? Math.min(1, ((hyp(p.vx, p.vz) + 2) * dt) / d) : 0;
        p.ox += dx * k;
        p.oz += dz * k;
        if (d > 0.01) p.vx = p.vz = 0; // stopped by the facade / kerb line: drops there
        if (p.air <= 0 && p.vy < 0) {
          p.air = 0;
          p.pitch = 0;
          p.vx = p.vz = 0;
          startReact(p, 'down', LIE_T);
          setClip(p, 'fall', 99); // clamps to the last frame: lying
          p.fade = 1;
          gather(p);
        }
        break;
      }
      case 'down':
        if (u >= 1) {
          startReact(p, 'getup', GETUP_T);
          p.clip = 'fall';
          p.ct = 99;
        }
        break;
      case 'getup':
        if (u >= 1) faceAngry(p);
        break;
      case 'angry':
        p.yaw = turnTo(p.yaw, Math.atan2(player.x - p.x, player.z - p.z), dt);
        trackGap(p); // a startle is over before a fast car has gone by
        if (u >= 1) endReact(p);
        break;
      case 'film':
        p.yaw = turnTo(p.yaw, Math.atan2(p.ax - p.x, p.az - p.z), dt);
        if (u >= 1) endReact(p);
        break;
      case 'gather': {
        const v = peds[p.focus];
        const there = v.active && v.gen === p.focusGen;
        // two walking up bump into each other: now and then that's an argument (one roll each)
        if (p.role === 0 && p.cue < 0) {
          for (const o of peds) {
            if (o === p || o.react !== 'gather' || o.focus !== p.focus || Math.abs(o.x - p.x) > 0.5 || Math.abs(o.z - p.z) > 0.5) continue;
            p.role = 2;
            if (o.cue < 0 && rand() < 0.3) return argue(p, o);
            break;
          }
        }
        if (walkOffset(p, 1.4, dt)) {
          if (there) p.yaw = turnTo(p.yaw, Math.atan2(v.x - p.x, v.z - p.z), dt);
          setClip(p, FILMERS.has(p.arch) && p.rand < 0.35 ? 'film' : (Math.floor((time + p.id * 1.7) / 2.5) + p.id) % 2 ? 'talk' : 'idle');
          if (p.cue >= 0) {
            bark('hey', p, 'gather');
            p.cue = -1;
          }
        }
        // the one knocked down is back on their feet (or gone): drift off a few seconds later
        if (p.reactDur === 99 && (!there || (v.react !== 'tumble' && v.react !== 'down' && v.react !== 'getup'))) p.reactDur = p.rt + rr([2.5, 4.5]);
        if (p.rt >= p.reactDur) endReact(p);
        break;
      }
      case 'argue': {
        const o = peds[p.focus];
        if (walkOffset(p, 1.2, dt) && o.active) {
          p.yaw = turnTo(p.yaw, Math.atan2(o.x - p.x, o.z - p.z), dt);
          setClip(p, (Math.floor(p.rt / 1.2) + p.role) % 2 ? 'talk' : 'angry');
        }
        if (p.cue >= 0 && p.rt >= p.cue) {
          bark('grumble', p, 'argue');
          p.cue = -1;
        }
        if (u >= 1) endReact(p);
        break;
      }
    }
  }
  // Walks the reaction offset towards (toX, toZ); true once there.
  function walkOffset(p: Ped, v: number, dt: number) {
    const dx = p.toX - p.ox, dz = p.toZ - p.oz;
    const d = hyp(dx, dz);
    if (d < 0.05) return true;
    const st = Math.min(d, v * dt);
    p.ox += (dx / d) * st;
    p.oz += (dz / d) * st;
    p.yaw = turnTo(p.yaw, Math.atan2(dx, dz), dt);
    setClip(p, p.walkClip === 'walk_carry' ? 'walk_carry' : 'walk');
    return false;
  }
  function faceAngry(p: Ped) {
    startReact(p, 'angry', ANGRY_T);
    setClip(p, p.arch === 'teyze' && rand() < 0.5 ? 'stop' : 'angry');
    p.scared = false;
    bark('fist', p);
  }

  // ---------- bystanders (S7): filming, gathering round someone knocked down, arguing, the horn ----------
  // Free to be pulled into an incident: standing or walking on a sidewalk / in a zone, not mid-street, not seated.
  function bystander(p: Ped) {
    if (!p.active || p.kid || p.vendor >= 0 || p.mode === 'fixed' || p.react !== 'none' || p.seat >= 0 || p.zseat >= 0) return false;
    return !(p.mode === 'nav' && p.legs[p.li]?.kind === 'cross');
  }
  function film(x: number, z: number) {
    if (time < filmCd) return;
    filmCd = time + FILM_CD;
    let n = 0;
    for (const p of peds) {
      if (n >= 2 || !bystander(p) || !FILMERS.has(p.arch) || rand() > 0.3) continue;
      if ((p.x - x) ** 2 + (p.z - z) ** 2 > FILM_R * FILM_R) continue;
      startReact(p, 'film', rr([3, 5]));
      p.ax = x;
      p.az = z;
      setClip(p, 'film');
      n++;
    }
  }
  // Someone knocked down: 2–4 people nearby walk up and stand round them; sometimes two others start arguing.
  function gather(v: Ped) {
    const near: { p: Ped; d: number }[] = [];
    for (const p of peds) {
      if (p === v || !bystander(p) || p.leader === v.id || v.leader === p.id) continue;
      const d = hyp(p.x - v.x, p.z - v.z);
      if (d < GATHER_R && nav.lineOfSight(p.x, p.z, v.x, v.z)) near.push({ p, d });
    }
    near.sort((a, b) => a.d - b.d);
    const n = Math.min(near.length, 2 + Math.floor(rand() * 3));
    const angles: number[] = [];
    for (let k = 0; k < n; k++) {
      const p = near[k].p;
      let a = Math.atan2(p.x - v.x, p.z - v.z);
      for (const b of angles) if (Math.abs(wrap(a - b)) < 0.8) a = b + (wrap(a - b) < 0 ? -0.8 : 0.8);
      angles.push(a);
      const r = rr([1.5, 2.5]);
      startReact(p, 'gather', 99);
      // round someone lying in the street, onlookers stay on the kerb
      const [gx, gz] = offRoad(p, v.x + Math.sin(a) * r, v.z + Math.cos(a) * r);
      p.toX = p.ox + gx - p.x;
      p.toZ = p.oz + gz - p.z;
      p.focus = v.id;
      p.focusGen = v.gen;
      p.cue = k === 0 ? 0 : -1;
      p.role = 0;
    }
    if (rand() > ARGUE_CHANCE) return;
    // two others close together (not gathering) have it out
    for (let i = n; i < near.length; i++) {
      for (let j = i + 1; j < near.length; j++) {
        const a = near[i].p, b = near[j].p;
        if (a.arch === 'simitci' || b.arch === 'simitci' || hyp(a.x - b.x, a.z - b.z) > 5) continue;
        argue(a, b);
        return;
      }
    }
  }
  function argue(a: Ped, b: Ped) {
    const mx = (a.x + b.x) / 2, mz = (a.z + b.z) / 2;
    const d = hyp(a.x - b.x, a.z - b.z) || 1;
    const ux = (a.x - b.x) / d, uz = (a.z - b.z) / d;
    const dur = rr([3, 4]);
    [a, b].forEach((p, k) => {
      const sg = k ? -1 : 1;
      startReact(p, 'argue', dur);
      const [tx, tz] = offRoad(p, mx + ux * sg * 0.65, mz + uz * sg * 0.65);
      p.toX = p.ox + tx - p.x;
      p.toZ = p.oz + tz - p.z;
      p.focus = (k ? a : b).id;
      p.role = k;
      p.cue = k ? 1.35 : 0.1; // one after the other
    });
  }
  // The player's horn: people ahead within HONK_R turn round to look, someone close steps back, and now and then the
  // nearest shakes a fist and grumbles. Holding or spamming the horn: one reaction per HONK_CD, per person HONK_PED_CD.
  function honk(x: number, z: number, heading: number) {
    if (time < honkCd) return;
    honkCd = time + HONK_CD;
    const fx = Math.sin(heading), fz = Math.cos(heading);
    let barker: Ped | null = null;
    let bd = Infinity;
    for (const p of peds) {
      if (!p.active || p.mode === 'fixed' || p.hornT > time) continue;
      const dx = p.x - x, dz = p.z - z;
      const d = hyp(dx, dz);
      if (d > HONK_R || (dx * fx + dz * fz) < d * HONK_CONE) continue;
      if (p.mode === 'nav' && p.legs[p.li]?.kind === 'cross' && p.crossState === 2) {
        p.hurry = true; // in the street: get a move on
        continue;
      }
      if (p.react !== 'none' && p.react !== 'look') continue;
      p.hornT = time + HONK_PED_CD;
      if (p.seat >= 0 || p.zseat >= 0) {
        startReact(p, 'look', 1.2); // seated: just turns to look
        p.toX = p.ox;
        p.toZ = p.oz;
        continue;
      }
      if (!p.kid && d < bd) [barker, bd] = [p, d];
      startReact(p, 'look', 1.3);
      setClip(p, 'idle');
      // close to the car: a step back, away from it
      if (d < 6) reachTo(p, ...(clampTarget(p, p.x + (dx / (d || 1)) * 0.7, p.z + (dz / (d || 1)) * 0.7, 0) as [number, number]), 0.7);
      else [p.toX, p.toZ] = [p.ox, p.oz];
    }
    if (barker && time > hornBarkT) {
      hornBarkT = time + HORN_BARK_CD;
      bark('grumble', barker, 'horn');
      startReact(barker, 'angry', ANGRY_T);
      setClip(barker, 'angry');
    }
  }
  // Now and then someone (an esnaf first) has a word for a player driving slowly by.
  function passRemark(dt: number) {
    passT -= dt;
    if (passT > 0) return;
    passT = PASS_EVERY;
    const sp = hyp(player.vx, player.vz);
    if (!live || time < passCd || sp < 1 || sp > 7) return;
    let best: Ped | null = null;
    let bd = Infinity;
    for (const p of peds) {
      if (!p.active || p.kid || p.react !== 'none' || p.mode === 'fixed') continue;
      const d = hyp(p.x - player.x, p.z - player.z) * (p.arch === 'esnaf' ? 0.5 : 1);
      if (d < PASS_R && d < bd) [best, bd] = [p, d];
    }
    if (!best || rand() > PASS_CHANCE) return;
    passCd = time + PASS_CD;
    bark('hey', best, 'pass');
  }
  function endReact(p: Ped) {
    p.react = 'none';
    p.air = 0;
    p.pitch = 0;
  }
  // Closest distance between the ped and the player car's box while it passes; a fast close pass is a near miss.
  function trackGap(p: Ped) {
    if (!p.carFast) return;
    const rx = p.x - player.x, rz = p.z - player.z;
    const fx = Math.sin(player.heading), fz = Math.cos(player.heading);
    const along = Math.abs(rx * fx + rz * fz) - 2.25;
    const side = Math.abs(rx * fz - rz * fx) - 0.93;
    const gap = hyp(Math.max(0, along), Math.max(0, side));
    p.minGap = Math.min(p.minGap, gap);
    const sp = hyp(player.vx, player.vz) || 1;
    if ((rx * player.vx + rz * player.vz) / sp < -2.8 && p.minGap < NEAR_GAP && p.hitCd <= 0) {
      p.carFast = false;
      if (live && nearCd <= 0) {
        events.push({ type: 'nearMiss', target: 'ped' });
        nearCd = NEAR_CD;
      }
      stats.nearMisses++;
      p.scared = true;
      if (rand() < 0.5) film(p.x, p.z);
    }
  }
  function turnTo(yaw: number, goal: number, dt: number) {
    const d = wrap(goal - yaw);
    return yaw + Math.sign(d) * Math.min(Math.abs(d), TURN_RATE * dt);
  }

  // ---------- navigation step ----------
  // Peds on the same sidewalk, for avoidance (refilled each frame). The arrays are kept and refilled up to `n`:
  // `length = 0` would make V8 drop their backing store and reallocate it on the next push, every frame.
  type Bucket = { ids: number[]; n: number };
  const buckets = new Map<number, Bucket>();
  const me: PedCar = { x: 0, z: 0, vx: 0, vz: 0, heading: 0, halfL: 2.25, halfW: 0.93 };
  const bkey = (e: number, side: Side) => e * 2 + (side > 0 ? 1 : 0);

  // Lane keeping on a crowded sidewalk: everything standing ahead (map props, queues, chat rings, people) and
  // everyone coming the other way blocks a slice of the width; walk in the free slice nearest to where we are,
  // keeping right of oncoming people. With no room on the sidewalk, wait ("pardon"): nobody steps down onto the
  // street. Returns a speed factor.
  // Flat pair lists with their used length (see buckets on why not `length = 0`).
  const blocks: number[] = [];
  const slices: number[] = [];
  let nBlocks = 0;
  let nSlices = 0;
  function avoid(p: Ped, dt: number): number {
    const hi = Math.min(BAND[1], nav.wallOff(p.edge, p.side, p.s));
    const list = buckets.get(bkey(p.edge, p.side));
    const lo = KERB_IN;
    // Held up a while: squeeze past props and people (brushing them) rather than stand there for good.
    const squeeze = p.squeezeT > 1;
    const clear = squeeze ? 0.06 : PED_R;
    const room = squeeze ? 0.3 : 0.5;
    nBlocks = 0;
    let factor = 1;
    let nearest = 99;
    const look = 2.6;
    let inside = false;
    let blocked = false;
    for (const o of nav.obstacles(p.edge, p.side)) {
      const ds = (o.s - p.s) * p.dir;
      if (ds < -o.r - 0.2 || ds > look + o.r) continue;
      blocks[nBlocks++] = o.off - o.r - clear;
      blocks[nBlocks++] = o.off + o.r + clear;
      if (Math.abs(ds) < o.r + 0.1 && Math.abs(o.off - p.off) < o.r + clear - 0.05) inside = true;
      else if (Math.abs(o.off - p.off) < o.r + clear) nearest = Math.min(nearest, ds - o.r);
    }
    let keepRight = false;
    if (list) {
      for (let t = 0; t < list.n; t++) {
        const j = list.ids[t];
        if (j === p.id) continue;
        const q = peds[j];
        if (q.leader === p.id || p.leader === q.id) continue;
        const ds = (q.s - p.s) * p.dir;
        if (ds <= 0 || ds > look) continue;
        const still = q.moving < 0.3;
        const oncoming = !still && q.dir !== p.dir;
        if (!still && !oncoming && q.moving >= p.speed * 0.8) continue; // same way, keeping pace
        if (!still && !oncoming) {
          // slower ahead: overtake if there's room, else tag along
          if (Math.abs(q.off - p.off) < 0.6) factor = Math.min(factor, Math.max(0.4, q.moving / p.speed));
        }
        blocks[nBlocks++] = q.off - room;
        blocks[nBlocks++] = q.off + room;
        if (oncoming) keepRight = true;
        if (Math.abs(q.off - p.off) < room) nearest = Math.min(nearest, ds - 0.4);
      }
    }
    // free slices of [lo, hi]
    let goal = Math.min(Math.max(p.homeOff, lo), hi);
    if (nBlocks) {
      // Flat [a, b] pairs, sorted by a in place (stable, a handful of entries): no per-ped arrays every frame.
      for (let i = 2; i < nBlocks; i += 2) {
        const a = blocks[i], b = blocks[i + 1];
        let j = i - 2;
        for (; j >= 0 && blocks[j] > a; j -= 2) {
          blocks[j + 2] = blocks[j];
          blocks[j + 3] = blocks[j + 1];
        }
        blocks[j + 2] = a;
        blocks[j + 3] = b;
      }
      const right = -p.side * p.dir; // + off when the right hand is towards the wall
      // Free slices of [lo, hi] (flat pairs too), then the best-scoring one wide enough to walk (blocks already
      // hold our radius); the first wins a tie.
      nSlices = 0;
      let at = lo;
      for (let i = 0; i < nBlocks; i += 2) {
        if (blocks[i] > at) {
          slices[nSlices++] = at;
          slices[nSlices++] = Math.min(blocks[i], hi);
        }
        at = Math.max(at, blocks[i + 1]);
        if (at >= hi) break;
      }
      if (at < hi) {
        slices[nSlices++] = at;
        slices[nSlices++] = hi;
      }
      let bestA = 0, bestB = 0, bestScore = Infinity;
      for (let i = 0; i < nSlices; i += 2) {
        const a = slices[i], b = slices[i + 1];
        if (b - a < 0.04) continue;
        const sc = sliceScore(p, a, b, keepRight, right);
        if (sc < bestScore) {
          bestScore = sc;
          bestA = a;
          bestB = b;
        }
      }
      if (bestScore === Infinity) {
        blocked = true;
        // still no way past after squeezing: brush through the props rather than step into the street
        factor = nearest < 1 && p.squeezeT < 2.5 ? 0 : Math.min(factor, 0.4);
      } else {
        const pad = Math.min(0.1, (bestB - bestA) / 2);
        goal = Math.min(Math.max(goal, bestA + pad), bestB - pad);
      }
    }
    p.squeezeT = blocked ? p.squeezeT + dt : 0;
    if (inside) factor = Math.max(factor, 0.3); // spawned or shoved into a prop: walk out of it
    // Sidestep before walking into it.
    const lateral = Math.abs(goal - p.off);
    if (lateral > 0.25 && nearest < 1.2) factor = Math.min(factor, nearest < 0.5 ? 0.1 : 0.45);
    p.offGoal = goal;
    p.off += Math.sign(goal - p.off) * Math.min(lateral, LAT_RATE * dt);
    return factor;
  }

  function stepNav(p: Ped, dt: number) {
    const l = p.legs[p.li];
    if (!l) return arrive(p);
    const per = PERSONA[p.arch];
    if (l.kind === 'side') {
      const f = avoid(p, dt);
      const v = p.speed * f;
      const rem = (l.s1 - p.s) * p.dir;
      const step = Math.min(rem, v * dt);
      p.s += step * p.dir;
      p.moving = step / dt;
      const q = nav.at(l.edge, p.s, nav.lat(l.edge, l.side, p.off));
      setBase(p, q.x, q.y + (p.off < 0 ? 0 : CURB), q.z);
      if (rem - step < 0.02) nextLeg(p);
      return;
    }
    if (l.kind === 'line') {
      p.lt += p.speed * dt;
      p.moving = p.speed;
      let d = p.lt;
      let k = 1;
      for (; k < l.pts.length; k++) {
        const seg = hyp(l.pts[k][0] - l.pts[k - 1][0], l.pts[k][1] - l.pts[k - 1][1]);
        if (d <= seg || k === l.pts.length - 1) {
          const u = seg > 0 ? Math.min(1, d / seg) : 1;
          const a = l.pts[k - 1], b = l.pts[k];
          setBase(p, a[0] + (b[0] - a[0]) * u, nav.at(l.edge, l.s, 0).y + CURB, a[1] + (b[1] - a[1]) * u);
          d = u >= 1 ? 0 : -1;
          break;
        }
        d -= seg;
      }
      if (d >= 0) {
        p.edge = l.edge;
        p.side = l.side;
        p.s = l.s;
        p.off = WALK_OFF;
        nextLeg(p);
      }
      return;
    }
    // ---- crossing ----
    const e = edges[l.edge];
    const cs = l.s + p.crossDs; // this ped's curb slot
    const wo = CURB_WAIT_OFF + p.crossRow * 0.7;
    if (p.crossState === 0) {
      // step up to the curb slot (or back onto the kerb after a squeeze into the street)
      const dOff = wo - p.off, dS = cs - p.s;
      const d = hyp(dOff, dS);
      const k = d > 0 ? Math.min(1, (LAT_RATE * 1.5 * dt) / d) : 1;
      p.off += dOff * k;
      p.s += dS * k;
      p.moving = 0.6;
      const q = nav.at(l.edge, p.s, nav.lat(l.edge, l.from, p.off));
      setBase(p, q.x, q.y + CURB, q.z);
      if (d * (1 - k) < 0.01) {
        p.crossState = 1;
        p.crossWait = 0;
      }
      return;
    }
    const total = crossLen(p, l.edge);
    const v = p.hurry ? RUN : p.speed;
    if (p.crossState === 1) {
      p.moving = 0;
      p.crossWait += dt;
      const q = nav.at(l.edge, cs, nav.lat(l.edge, l.from, wo));
      setBase(p, q.x, q.y + CURB, q.z);
      // look along the street while waiting
      p.yaw = turnTo(p.yaw, Math.atan2(-l.from * q.dirZ, l.from * q.dirX) + Math.sin(time * 1.3 + p.id) * 0.9, dt);
      // impatience lowers the margin
      const need = (e.width + 1 + p.crossRow * 0.7) / p.speed + Math.max(0.3, p.margin - p.crossWait * 0.12);
      const g = gapOk(l.edge, cs, need, per.brakeTrust, true);
      // A car held at this crossing for a while gets its turn: newcomers let it pass (teyze, rarely, doesn't).
      const fair = !heldBy(p, l.edge, cs, (e.width + 1 + p.crossRow * 0.7) / v + CLAIM_LEAD);
      if (g.ok && fair && p.crossWait > 0.4) {
        p.crossState = 2;
        p.lt = 0;
        p.leadT = CLAIM_LEAD; // claimed at the curb first, so cars brake before we step off
        p.handDone = false;
        p.stopV = 0;
        p.glare = false;
        if (g.trusting) {
          p.handT = 1.0;
          if (gapOk(l.edge, cs, need, false).ok === false) bark('stop', p);
        }
        // teyze: hand up at the player's car coming this way (well clear, the strict gap saw to that), then walks
        if (per.brakeTrust && !p.kid && playerComing(p.x, p.z)) {
          p.handT = 1.0;
          p.handDone = true;
          p.stopV = Math.max(0.01, hyp(player.vx, player.vz));
          bark('stop', p, 'stopTraffic');
        }
      }
      if (p.crossWait > 40) {
        // give up: go round another way
        pickGoal(p);
      }
      return;
    }
    // crossing
    if (p.leadT > 0) {
      p.leadT -= dt;
      p.moving = 0;
      // still at the curb: a car that can no longer stop, or one that has waited its turn, cancels the decision
      if (!gapOk(l.edge, cs, (e.width + 1 + p.crossRow * 0.7) / v, per.brakeTrust, true).ok || heldBy(p, l.edge, cs, (e.width + 1 + p.crossRow * 0.7) / v + p.leadT)) {
        p.crossState = 1;
        p.leadT = 0;
        p.handT = 0;
      }
      return;
    }
    if (p.handT > 0) {
      p.handT -= dt; // teyze stops for a moment, hand up
      p.moving = 0;
      if (p.stopV > 0) p.yaw = turnTo(p.yaw, Math.atan2(player.x - p.x, player.z - p.z), dt);
    } else {
      p.lt += (p.crossBack ? -v : v) * dt;
      p.moving = v;
    }
    if (p.crossBack && p.lt <= 0) {
      // back on the curb we came from: wait for the next gap
      p.crossState = 1;
      p.crossBack = false;
      p.hurry = false;
      p.crossWait = 0;
      p.side = l.from;
      const q = nav.at(l.edge, cs, nav.lat(l.edge, l.from, wo));
      setBase(p, q.x, q.y + CURB, q.z);
      return;
    }
    const u = Math.min(1, Math.max(0, p.lt / total));
    const latA = nav.lat(l.edge, l.from, wo);
    const latB = nav.lat(l.edge, -l.from as Side, WALK_OFF);
    const lat = latA + (latB - latA) * u;
    const q = nav.at(l.edge, cs, lat);
    setBase(p, q.x, q.y + (Math.abs(lat) > e.width / 2 ? CURB : 0), q.z);
    p.side = (lat > 0 ? 1 : -1) as Side;
    // a car that will now arrive before we're across: hurry (teyze: hand up again)
    if (p.handT <= 0 && u < 0.92 && !p.crossBack) {
      const left = (total - p.lt) / v;
      const g = gapOk(l.edge, cs, left * 0.8, false);
      if (!g.ok) {
        if (per.brakeTrust && u < 0.8 && !p.handDone && rand() < dt * 2) {
          p.handT = 0.7; // once per crossing: the street shouldn't wait on her twice
          p.handDone = true;
          if (!p.kid && !gapCheck(playerCar, PLAYER_DECEL, l.edge, cs, left * 0.8, false)) {
            p.stopV = Math.max(0.01, hyp(player.vx, player.vz));
            bark('stop', p, 'stopTraffic');
          }
        }
        else p.hurry = true;
      }
    }
    // the player she held her hand up to keeps coming, fast and close: she glares once she's across
    if (p.stopV > 0 && hyp(player.vx, player.vz) > Math.max(4, p.stopV * 0.9) && (player.x - p.x) ** 2 + (player.z - p.z) ** 2 < 12 * 12) p.glare = true;
    if (u >= 1 && !p.crossBack) {
      p.edge = l.edge;
      p.side = -l.from as Side;
      p.s = cs;
      p.off = WALK_OFF;
      p.hurry = false;
      stats.crossings++;
      const glare = p.glare;
      p.stopV = 0;
      p.glare = false;
      nextLeg(p);
      // walk on from the curb slot we crossed at, not the crossing's centre line
      if (p.legs[p.li]?.kind === 'side' && p.mode === 'nav') p.s = cs;
      if (glare && p.react === 'none') {
        startReact(p, 'angry', ANGRY_T);
        setClip(p, 'angry');
        bark('grumble', p);
      }
    }
  }
  // The player's car within STOP_SEE_R of (x, z) and pointed at it.
  function playerComing(x: number, z: number) {
    const dx = x - player.x, dz = z - player.z;
    const d2 = dx * dx + dz * dz;
    return d2 < STOP_SEE_R * STOP_SEE_R && dx * Math.sin(player.heading) + dz * Math.cos(player.heading) > Math.sqrt(d2) * 0.5;
  }

  // Nobody shares a spot: idle people ease apart; people reacting (knocked down, angry, staggering) are pushed apart
  // and out of a stopped player car's footprint (+ SEP_CAR), so a mob forms a loose ring, never merged bodies.
  function spread(dt: number) {
    const hx = Math.sin(player.heading), hz = Math.cos(player.heading);
    const slowCar = hyp(player.vx, player.vz) < 3;
    for (const p of peds) {
      if (!p.active || p.mode === 'fixed') continue;
      const idle = p.react === 'none' && p.mode === 'dwell' && p.seat < 0 && p.chat < 0 && p.cart < 0 && p.vendor < 0;
      const zoneIdle = p.react === 'none' && p.mode === 'zone' && !p.zwalk && p.zseat < 0;
      const reacting = p.react !== 'none' && p.react !== 'tumble';
      if (!idle && !reacting && !zoneIdle) continue;
      let sx = 0, sz = 0;
      for (const o of peds) {
        if (o === p || !o.active || o.mode === 'fixed') continue;
        const dx = p.x - o.x, dz = p.z - o.z;
        if (Math.abs(dx) > SEP_R || Math.abs(dz) > SEP_R) continue;
        const d = hyp(dx, dz);
        if (d >= SEP_R) continue;
        const a = d > 1e-3 ? 1 / d : 0;
        // coincident: split by id so the two go opposite ways
        const ux = a ? dx * a : Math.sin(p.id * 2.4);
        const uz = a ? dz * a : Math.cos(p.id * 2.4);
        sx += ux * (SEP_R - d) * 0.5;
        sz += uz * (SEP_R - d) * 0.5;
      }
      if (reacting && slowCar) {
        // out of the car's footprint (+ clearance), sideways
        const rx = p.x - player.x, rz = p.z - player.z;
        const along = rx * hx + rz * hz;
        const side = rx * hz - rz * hx;
        const AL = 2.25 + SEP_CAR, AW = 0.93 + SEP_CAR;
        if (Math.abs(along) < AL && Math.abs(side) < AW) {
          const out = AW - Math.abs(side);
          const sg = Math.sign(side) || 1;
          sx += hz * sg * out;
          sz += -hx * sg * out;
        }
      }
      const m = hyp(sx, sz);
      if (m < 1e-4) continue;
      const k = Math.min(1, (reacting ? 1.6 : 0.6) * dt / m);
      let mx = sx * k, mz = sz * k;
      if (!reacting && !zoneIdle) {
        // along the street only, so nobody is eased into a wall
        const q = nav.at(p.edge, p.s, 0);
        const along = mx * q.dirX + mz * q.dirZ;
        mx = q.dirX * along;
        mz = q.dirZ * along;
      }
      // nor off the kerb (past a corner, say); someone already in the street (knocked down) is still eased clear of the car
      if (nav.roadDepth(p.x + mx, p.z + mz) > ROAD_OK && nav.roadDepth(p.x, p.z) <= ROAD_OK) continue;
      if (reacting) {
        p.ox += mx;
        p.oz += mz;
      } else {
        p.tx += mx;
        p.tz += mz;
        p.bx += mx;
        p.bz += mz;
      }
      p.x = p.bx + p.ox;
      p.z = p.bz + p.oz;
    }
  }

  function setBase(p: Ped, x: number, y: number, z: number) {
    p.bx = x;
    p.by = y;
    p.bz = z;
  }

  function stepDwell(p: Ped, dt: number) {
    p.dwellT += dt;
    const g = p.goal;
    // slot target: chat ring / simit queue are dynamic
    if (p.chat >= 0) {
      const c = chats[p.chat];
      const k = c.members.indexOf(p.id);
      const n = Math.max(2, c.members.length);
      const base = nav.at(c.edge, c.s, nav.lat(c.edge, c.side, Math.min(CHAT_OFF, nav.wallOff(c.edge, c.side, c.s) - CHAT_R - 0.1)));
      const a = (k / n) * Math.PI * 2 + c.edge;
      p.tx = base.x + Math.cos(a) * CHAT_R;
      p.tz = base.z + Math.sin(a) * CHAT_R;
      p.tyaw = Math.atan2(base.x - p.tx, base.z - p.tz);
      if (time > c.endT) {
        c.open = false;
        leaveGroups(p);
        return pickGoal(p);
      }
    } else if (p.cart >= 0) {
      const c = carts[p.cart];
      const k = c.queue.indexOf(p.id);
      const q = nav.at(c.edge, c.s - 0.4 - k * CART_SPACING, nav.lat(c.edge, c.side, queueOff(c)));
      p.tx = q.x;
      p.tz = q.z;
      p.tyaw = Math.atan2(q.dirX, q.dirZ);
      if (k === 0 && hyp(p.bx - p.tx, p.bz - p.tz) < 0.3) {
        c.serveT -= dt;
        if (c.serveT <= 0) {
          c.serveT = rr(SERVE_T);
          leaveGroups(p);
          return pickGoal(p);
        }
      }
    }
    const dx = p.tx - p.bx, dz = p.tz - p.bz;
    const d = hyp(dx, dz);
    if (d > 0.05) {
      const st = Math.min(d, Math.min(p.speed, 1.1) * dt);
      setBase(p, p.bx + (dx / d) * st, p.by, p.bz + (dz / d) * st);
      p.moving = st / dt;
    } else {
      p.moving = 0;
      if (p.react === 'none') p.yaw = turnTo(p.yaw, p.tyaw, dt);
    }
    const o = offAt(p, p.bx, p.bz);
    p.off = o.off;
    p.s = o.s;
    if (p.vendor >= 0) return;
    if (p.dwellT > p.dwellMax) {
      if ((g === 'door' || g === 'home' || g === 'shop') && !p.seen && p.follower < 0) {
        stats.enters++;
        return deactivate(p);
      }
      if (p.dwellT > p.dwellMax + 6 || (g !== 'door' && g !== 'home' && g !== 'shop')) {
        leaveGroups(p);
        pickGoal(p);
      }
    }
  }

  function stepFollower(p: Ped, dt: number) {
    const L = peds[p.leader];
    const l = L.legs[L.li];
    let tx: number;
    let tz: number;
    // waiting at a curb counts as on the sidewalk: "right behind" an adult facing along the street is in the road
    const atCurb = l?.kind === 'cross' && (L.crossState < 2 || L.leadT > 0);
    if ((L.mode === 'dwell' || l?.kind === 'side' || atCurb) && nav.ok[L.edge]) {
      // beside the adult, half a step behind, wherever the sidewalk has room; else right behind
      const wall = nav.wallOff(L.edge, L.side, L.s);
      const obs = nav.obstacles(L.edge, L.side);
      const free = (s: number, o: number) => o >= 0.3 && o <= wall && !obs.some((q) => Math.abs(q.s - s) < q.r + 0.2 && Math.abs(q.off - o) < q.r + 0.2);
      const sb = L.s - L.dir * 0.3;
      let off = [L.off + 0.5, L.off - 0.5].find((o) => free(sb, o));
      let ss = sb;
      if (off === undefined) {
        off = L.off;
        ss = L.s - L.dir * 0.75;
      }
      const q = nav.at(L.edge, Math.min(Math.max(ss, 0), edges[L.edge].length), nav.lat(L.edge, L.side, off));
      tx = q.x, tz = q.z;
      p.off = off;
    } else {
      // corners and crossings: right behind
      tx = L.bx - Math.sin(L.yaw) * 0.6, tz = L.bz - Math.cos(L.yaw) * 0.6;
      p.off = L.off;
    }
    const dx = tx - p.bx, dz = tz - p.bz;
    const d = hyp(dx, dz);
    const v = Math.max(L.moving * 1.25, d > 1.5 ? 2.6 : 1.2);
    const st = Math.min(d, v * dt);
    p.edge = L.edge;
    p.side = L.side;
    p.s = L.s;
    p.dir = L.dir;
    if (d > 1e-4) setBase(p, p.bx + (dx / d) * st, L.by, p.bz + (dz / d) * st);
    p.moving = st / Math.max(dt, 1e-3);
    if (p.react === 'none' && p.moving < 0.2) p.yaw = turnTo(p.yaw, L.yaw, dt);
  }

  // ---------- per-frame ----------
  function anim(p: Ped, dt: number) {
    if (p.react === 'none') {
      let c: Clip = 'idle';
      const l = p.legs[p.li];
      if (p.mode === 'nav' && l?.kind === 'cross' && p.crossState === 2 && p.handT > 0) c = 'stop';
      else if (p.mode === 'fixed' && p.plaza >= 0) c = 'sit';
      else if (p.moving > 2.4) c = 'run';
      else if (p.moving > 0.25) c = p.kid ? 'walk' : p.walkClip;
      else if (p.mode === 'dwell') {
        if (p.seat >= 0 && hyp(p.tx - p.bx, p.tz - p.bz) < 0.1) c = 'sit';
        else if (p.chat >= 0) c = (Math.floor((time + p.id * 3.7) / 4) + p.id) % 2 ? 'talk' : 'idle';
        else if (p.vendor >= 0) c = (Math.floor((time + p.id) / 6) % 3 === 0) ? 'talk' : 'idle';
        else if (p.goal === 'post') c = Math.floor((time + p.id * 2.3) / 5) % 4 === 0 ? 'talk' : 'idle';
        else if (p.goal === 'bus' || p.goal === 'door') c = p.rand < 0.4 ? 'phone' : 'idle';
        else if (p.goal === 'stall' && p.rand < 0.5) c = (Math.floor(time / 5 + p.id) % 3 === 0) ? 'talk' : 'idle';
      } else if (p.mode === 'zone') c = zoneClip(p);
      else if (p.mode === 'fixed') c = p.lt === 2 ? 'talk' : 'idle'; // the waiter at a table / the counter
      else if (p.leader >= 0) c = 'idle';
      setClip(p, c, rand() * 2);
    }
    let rate = 1;
    const loco = CLIP_SPEED[p.clip];
    if (loco && p.react === 'none') rate = Math.max(0.5, p.moving / (loco * (p.kid ? KID_SCALE : 1)));
    if (p.react === 'getup') {
      p.ct = Math.max(0, FALL_LEN * (1 - p.rt / GETUP_T)); // the fall clip backwards
    } else p.ct += dt * rate;
    p.pt += dt;
    p.fade = Math.min(1, p.fade + dt / FADE);
  }

  function zoneClip(p: Ped): Clip {
    if (p.zseat >= 0) return 'sit';
    if (p.arch === 'simitci' || p.arch === 'esnaf') return Math.floor((time + p.id * 2.3) / 5) % 3 === 0 ? 'talk' : 'idle';
    if (p.zspot >= 0 && spotCount(zones[p.zone], p.zspot) >= 2) return (Math.floor((time + p.id * 3.7) / 4) + p.id) % 2 ? 'talk' : 'idle';
    if (p.arch === 'oltaci') return 'idle';
    return p.rand < 0.45 ? 'phone' : 'idle';
  }

  // ---------- terraces: seated regulars (tea, tavla pairs facing over a table) and a waiter ----------
  // Spawned straight into place out of sight (or at a scene cut) like the simitçis; they leave only out of sight.
  const SEAT_CAST: Partial<Record<Archetype, number>> = { amca: 4, genc_m: 1.5, teyze: 1.5, business: 1.2, genc_f: 1.5 };
  function activateFixed(p: Ped, x: number, y: number, z: number, yaw: number, arch: Archetype) {
    const per = PERSONA[arch];
    p.active = true;
    p.gen++;
    p.arch = arch;
    p.kid = false;
    p.leader = p.follower = p.vendor = -1;
    p.rand = rand();
    p.speed = 1.2;
    p.walkClip = 'walk';
    p.margin = per.margin;
    p.bx = p.x = p.tx = x;
    p.bz = p.z = p.tz = z;
    p.by = p.y = y;
    p.yaw = yaw;
    p.ox = p.oz = p.air = p.vy = p.vx = p.vz = p.pitch = p.roll = 0;
    p.react = 'none';
    p.hitCd = 0;
    p.chat = p.cart = p.seat = -1;
    p.clip = p.prev = 'idle';
    p.ct = rand() * 3;
    p.fade = 1;
    p.unseenT = p.stuckT = p.handT = 0;
    p.seen = false;
    p.legs = [];
    p.li = 0;
    freshS7(p);
    p.lt = 0;
    p.moving = 0;
    p.dwellT = 0;
    p.dwellMax = rr(SIT_T);
    p.mode = 'fixed';
  }
  function plaza(fill: boolean) {
    if (!plazaSeats.length || !seatedMax) return;
    let seated = 0;
    let near = 0;
    for (const p of peds) if (p.active && p.mode === 'fixed' && p.plaza >= 0) seated++;
    const free: number[] = [];
    plazaSeats.forEach((st, i) => {
      if ((st.x - px) ** 2 + (st.z - pz) ** 2 > PLAZA_R * PLAZA_R) return;
      near++;
      if (st.taken < 0 && (fill || !seenAt(st.x, st.y, st.z))) free.push(i);
    });
    const want = Math.min(seatedMax, Math.round(near * PLAZA_FILL * Math.min(1, density)));
    if (seated < want && free.length) {
      // half the time sit opposite someone already there (tea and tavla come in pairs)
      const paired = free.filter((i) => plazaSeats.some((o, j) => j !== i && o.taken >= 0 && o.tx === plazaSeats[i].tx && o.tz === plazaSeats[i].tz));
      const i = paired.length && rand() < 0.5 ? pick(paired) : pick(free);
      const p = freeSlot(true);
      if (p) {
        const st = plazaSeats[i];
        activateFixed(p, st.x, st.y, st.z, st.yaw, weighted(SEAT_CAST));
        p.plaza = i;
        st.taken = p.id;
        stats.spawns++;
      }
    }
    counters.forEach((c, ci) => {
      if (c.waiter >= 0 || (c.x - px) ** 2 + (c.z - pz) ** 2 > PLAZA_R * PLAZA_R) return;
      if (!fill && seenAt(c.x, c.y, c.z)) return;
      if (plazaSeats.filter((st) => st.taken >= 0 && hyp(st.x - c.x, st.z - c.z) < WAITER_R).length < 2) return;
      let n = 0;
      for (const o of counters) if (o.waiter >= 0) n++;
      if (n >= WAITER_MAX) return;
      const p = freeSlot(true);
      if (!p) return;
      activateFixed(p, c.x, c.y, c.z, rand() * 6.28, 'genc_m');
      p.plaza = -2 - ci;
      p.dwellT = rr([1, 4]); // at the counter
      c.waiter = p.id;
      stats.spawns++;
    });
  }
  // Leave (out of sight only): tea finished, or the player has gone.
  function plazaLeave(p: Ped) {
    if (p.seen || p.unseenT < UNSEEN_T) return;
    const far = (p.bx - px) ** 2 + (p.bz - pz) ** 2 > (PLAZA_R + 15) ** 2;
    if (far || (p.plaza >= 0 && p.dwellT > p.dwellMax)) deactivate(p);
  }
  function stepFixed(p: Ped, dt: number) {
    p.dwellT += p.plaza >= 0 ? dt : 0;
    if (p.plaza >= 0) {
      p.moving = 0;
      p.yaw = plazaSeats[p.plaza].yaw;
      return plazaLeave(p);
    }
    // the waiter: counter -> a table with customers -> counter (lt: 0 to the counter, 1 to a table, 2 serving)
    const c = counters[-2 - p.plaza];
    if (p.dwellT > 0) {
      p.dwellT -= dt;
      p.moving = 0;
      if (p.dwellT <= 0) {
        if (p.lt === 2) [p.lt, p.wx, p.wz] = [0, c.x, c.z];
        else if (!waiterTable(p, c)) p.dwellT = 2;
      }
      return plazaLeave(p);
    }
    const dx = p.wx - p.bx, dz = p.wz - p.bz;
    const d = hyp(dx, dz);
    const st = Math.min(d, p.speed * dt);
    if (d > 0.02) {
      p.bx += (dx / d) * st;
      p.bz += (dz / d) * st;
      p.yaw = turnTo(p.yaw, Math.atan2(dx, dz), dt);
    }
    p.moving = st / dt;
    if (d - st < 0.05) {
      p.dwellT = p.lt === 1 ? rr([2.5, 4]) : rr([3, 7]);
      if (p.lt === 1) p.lt = 2;
    }
    plazaLeave(p);
  }
  // A table with someone at it, reachable in a straight line clear of the other tables and the seated.
  function waiterTable(p: Ped, c: { x: number; z: number }) {
    const busy = plazaSeats.filter((st) => st.taken >= 0 && hyp(st.tx - c.x, st.tz - c.z) < WAITER_R);
    for (let k = 0; k < 6 && busy.length; k++) {
      const t = pick(busy);
      const vx = p.bx - t.tx, vz = p.bz - t.tz;
      // stand beside the table, not on a stool: the side square to the stool pair
      const sx = t.x - t.tx, sz = t.z - t.tz;
      const sl = hyp(sx, sz) || 1;
      let ax = -sz / sl, az = sx / sl;
      if (ax * vx + az * vz < 0) [ax, az] = [-ax, -az];
      const gx = t.tx + ax * 0.75, gz = t.tz + az * 0.75;
      if (!clearLine(p.bx, p.bz, gx, gz, t.tx, t.tz)) continue;
      [p.lt, p.wx, p.wz] = [1, gx, gz];
      return true;
    }
    return false;
  }
  function clearLine(ax: number, az: number, bx: number, bz: number, skipX: number, skipZ: number) {
    const dx = bx - ax, dz = bz - az;
    const l2 = dx * dx + dz * dz || 1;
    const dist2 = (x: number, z: number) => {
      const u = Math.min(1, Math.max(0, ((x - ax) * dx + (z - az) * dz) / l2));
      return (ax + dx * u - x) ** 2 + (az + dz * u - z) ** 2;
    };
    for (const st of plazaSeats) {
      if (st.tx !== skipX || st.tz !== skipZ) {
        if (dist2(st.tx, st.tz) < 0.55 * 0.55) return false; // another table
      }
      if (st.taken >= 0 && dist2(st.x, st.z) < 0.35 * 0.35 && hyp(st.x - bx, st.z - bz) > 0.5) return false;
    }
    return true;
  }

  function vendors(fill: boolean) {
    let n = 0;
    for (const c of carts) if (c.vendor >= 0) n++;
    if (n >= VENDOR_MAX) return;
    let best = -1;
    let bd = 130;
    carts.forEach((c, i) => {
      const d = hyp(c.x - px, c.z - pz);
      if (c.vendor < 0 && d < bd && (fill || d > SPAWN_MIN * 0.5)) [best, bd] = [i, d];
    });
    if (best >= 0) spawnVendor(best, fill);
  }

  function population(dt: number) {
    refreshNear();
    spawnT -= dt;
    zoneT -= dt;
    if (zoneT <= 0) {
      zoneT = 0.5;
      zonesTick();
    }
    // the zones near the player take their share; the side streets get the rest
    const all = target();
    const want = Math.max(Math.round(all * ZONE_STREET_MIN), all - zoneWantSum);
    let n = 0;
    for (const z of zones) z.n = 0;
    for (const p of peds) {
      if (!p.active || p.vendor >= 0 || p.kid || p.mode === 'fixed') continue;
      if (p.mode === 'zone') zones[p.zone].n++;
      else n++;
    }
    if (spawnT <= 0 && n < want) {
      spawnT = SPAWN_EVERY;
      trySpawn(false);
    }
    zoneSpawnT -= dt;
    if (zoneSpawnT <= 0 && zones.length) {
      zoneSpawnT = ZONE_SPAWN_EVERY;
      for (let k = 0; k < zones.length; k++) {
        const zi = (zoneRR + k) % zones.length;
        if (zones[zi].n < zones[zi].want) {
          trySpawnZone(zi, false);
          zoneRR = zi + 1;
          break;
        }
      }
    }
    vendorT -= dt;
    if (vendorT <= 0) {
      vendorT = 0.5;
      vendors(false);
      plaza(false);
      esnafTick(false);
    }
    for (const p of peds) {
      if (!p.active) continue;
      if (p.kid && p.leader >= 0) continue; // goes with the adult
      if (p.mode === 'fixed') continue; // plaza() decides
      if (p.seen || p.unseenT < UNSEEN_T) continue;
      if (p.follower >= 0 && (peds[p.follower].seen || peds[p.follower].unseenT < UNSEEN_T)) continue;
      if (p.mode === 'zone') {
        // leaves (out of sight) when its zone is no longer near the player, or holds too many
        const z = zones[p.zone];
        if (p.react === 'none' && (!z.near || z.n > z.want + 1)) {
          deactivate(p);
          z.n--;
        }
        continue;
      }
      const d = hyp(p.x - px, p.z - pz);
      const surplus = n > want + 1 && d > SURPLUS_FAR;
      // Recycle people left behind a driving player so they can be spawned ahead (out of view).
      const sp = hyp(player.vx, player.vz);
      const behind = sp > AHEAD_MIN_SPEED && d > SURPLUS_FAR * 1.3 && ((p.x - px) * player.vx + (p.z - pz) * player.vz) / (d * sp) < -0.3;
      if (d > DESPAWN_FAR || surplus || behind || p.stuckT > STUCK_T) {
        if (p.stuckT > STUCK_T) stats.stuck++;
        if (p.follower >= 0) {
          const k = peds[p.follower];
          k.leader = -1;
          deactivate(k);
        }
        deactivate(p);
        n--;
      }
    }
  }

  // Cars waiting on crossers, tracked per car (matched by position frame to frame), not per crossing: a stream of
  // people crossing at slightly different spots, from both sides, must still let a car through after HOLD_MAX.
  type Waiter = { x: number; z: number; t: number; idle: number; seen: boolean };
  const waiters: Waiter[] = [];
  const claimPts: number[] = [];
  let nClaimPts = 0; // used length (see buckets)
  function holds(dt: number) {
    nClaimPts = 0;
    for (const p of peds) {
      const l = p.legs[p.li];
      if (!p.active) continue;
      if ((p.mode === 'nav' && l?.kind === 'cross' && p.crossState === 2) || p.react === 'down' || p.react === 'getup') {
        claimPts[nClaimPts++] = p.x;
        claimPts[nClaimPts++] = p.z;
      }
    }
    for (const w of waiters) w.seen = false;
    const track = (c: { x: number; z: number; vx: number; vz: number; heading: number }) => {
      if (hyp(c.vx, c.vz) > WAIT_SPEED) return;
      const hx = Math.sin(c.heading), hz = Math.cos(c.heading);
      let blocked = false;
      for (let i = 0; i < nClaimPts && !blocked; i += 2) {
        const dx = claimPts[i] - c.x, dz = claimPts[i + 1] - c.z;
        blocked = dx * dx + dz * dz < WAIT_R * WAIT_R && dx * hx + dz * hz > -3;
      }
      let w: Waiter | undefined;
      let bd = 3 * 3;
      for (const o of waiters) {
        const d2 = (o.x - c.x) ** 2 + (o.z - c.z) ** 2;
        if (!o.seen && d2 < bd) [w, bd] = [o, d2];
      }
      if (!w) {
        if (!blocked) return;
        w = { x: c.x, z: c.z, t: 0, idle: 0, seen: false };
        waiters.push(w);
      }
      w.x = c.x;
      w.z = c.z;
      w.seen = true;
      // short gaps in the stream don't reset the wait
      w.idle = blocked ? 0 : w.idle + dt;
      w.t += dt;
    };
    track(player);
    for (const c of ai) track(c);
    // moved off (or nothing to wait for any more: a parked car next to a crossing never holds it)
    for (let i = waiters.length - 1; i >= 0; i--) if (!waiters[i].seen || waiters[i].idle > 3) waiters.splice(i, 1);
  }
  // Would crossing here (taking `need` s) keep a waiting car past its turn? A car that has waited HOLD_MAX lets
  // nobody new step off; before that, only crossings done within HOLD_BUDGET of its wait start. A rare teyze
  // takes a little more.
  function heldBy(p: Ped, e: number, s: number, need: number) {
    if (!waiters.length) return false;
    const q = nav.at(e, s, 0);
    const qx = q.x, qz = q.z;
    const budget = HOLD_BUDGET + (p.arch === 'teyze' && p.rand < 0.08 ? 1.5 : 0);
    for (const w of waiters) {
      if ((w.x - qx) ** 2 + (w.z - qz) ** 2 > (WAIT_R + 4) ** 2) continue;
      if (w.t >= HOLD_MAX || w.t + need > budget) return true;
    }
    return false;
  }

  // Pooled claim objects, overwritten each call (city.ts copies what it needs right away).
  const claimPool: CrossingClaim[] = [];
  function claims(out: CrossingClaim[]) {
    let n = 0;
    for (const p of peds) {
      if (!p.active) continue;
      const l = crossingLeg(p);
      // someone knocked down lies (and gets up) where they landed, not on the crossing line: claim that spot
      const lying = p.react === 'tumble' ? 1 + LIE_T + GETUP_T + ANGRY_T : p.react === 'down' ? LIE_T - p.rt + GETUP_T + ANGRY_T
        : p.react === 'getup' ? GETUP_T - p.rt + ANGRY_T : p.react === 'angry' && l ? ANGRY_T - p.rt : 0;
      const edge = l?.edge ?? (lying > 0 ? p.edge : -1);
      if (edge < 0) continue;
      const e = edges[edge];
      const pr = nav.project(edge, p.x, p.z);
      if (!l && Math.abs(pr.lat) > e.width / 2 + 0.3) continue; // landed on the sidewalk
      const v = p.hurry ? RUN : Math.max(p.speed, 0.5);
      const left = l ? (p.crossBack ? p.lt : crossLen(p, edge) - p.lt) / v + Math.max(0, p.handT) + p.leadT : 0;
      const s = Math.min(Math.max(pr.s, 0), e.length);
      const c = (claimPool[n] ??= { edgeId: 0, s: 0, halfWidth: 0, lat: 0, until: 0 });
      c.edgeId = edge;
      c.s = s;
      c.halfWidth = lying > 0 ? 1.8 : CROSS_HALF;
      c.lat = pr.lat;
      c.until = left + Math.max(0, lying) + 0.5;
      out[n++] = c;
    }
    out.length = n;
    return out;
  }

  function update(dt: number, car: CarSample, cars: readonly PedCar[], v: PedView, clock01: number, isLive: boolean, out: CityEvent[]) {
    time += dt;
    frameDt = dt;
    clock = clock01;
    live = isLive;
    events = out;
    player = car;
    ai = cars;
    view = v;
    px = car.x;
    pz = car.z;
    nearCd = Math.max(0, nearCd - dt);
    if (car.impact > CRASH_IMPACT) film(car.x, car.z);
    districtT -= dt;
    if (districtT <= 0) {
      district = districtAt(px, pz);
      districtT = 1;
    }
    me.x = car.x;
    me.z = car.z;
    me.vx = car.vx;
    me.vz = car.vz;
    me.heading = car.heading;
    playerOnKerb = nav.roadDepth(car.x, car.z) < ON_KERB || nav.roadDepth(car.x + car.vx * KERB_LEAD, car.z + car.vz * KERB_LEAD) < ON_KERB;
    holds(dt);
    for (const b of buckets.values()) b.n = 0;
    for (const p of peds) {
      if (!p.active || p.mode === 'fixed') continue;
      const k = bkey(p.edge, p.side);
      let b = buckets.get(k);
      if (!b) buckets.set(k, (b = { ids: [], n: 0 }));
      b.ids[b.n++] = p.id;
    }
    for (const p of peds) {
      if (!p.active) continue;
      if (p.mode === 'fixed') {
        stepFixed(p, dt);
        p.x = p.bx;
        p.z = p.bz;
        p.y = p.by;
        anim(p, dt);
        continue;
      }
      p.hitCd = Math.max(0, p.hitCd - dt);
      const bx = p.bx;
      const bz = p.bz;
      // reactions pre-empt the goal; the nav base keeps still meanwhile (except followers glued to the adult)
      threat(p, me, true);
      for (const c of cars) if (Math.abs(c.x - p.x) < THREAT_RANGE && Math.abs(c.z - p.z) < THREAT_RANGE) threat(p, c, false);
      if (p.react !== 'none') {
        stepReact(p, dt);
        p.moving = 0;
      } else {
        // walk back onto the path after a reaction / launch
        const off = hyp(p.ox, p.oz);
        if (off > 0.01) {
          const k = Math.min(off, 1.1 * dt) / off;
          p.ox -= p.ox * k;
          p.oz -= p.oz * k;
        }
        if (p.kid && p.leader >= 0) stepFollower(p, dt);
        else if (p.mode === 'nav') stepNav(p, dt);
        else if (p.mode === 'zone') stepZone(p, dt);
        else stepDwell(p, dt);
        if (off > 0.05 && p.moving < 0.3) p.moving = 1.1;
      }
      if (!p.active) continue;
      const mx = p.bx - bx, mz = p.bz - bz;
      if (p.react === 'none' && mx * mx + mz * mz > 1e-7) p.yaw = turnTo(p.yaw, Math.atan2(mx, mz), dt);
      // stuck: wants to move but doesn't (waiting at a curb, in a queue or for the adult is fine)
      const l = p.legs[p.li];
      const waiting = p.mode === 'dwell' || p.mode === 'zone' || p.leader >= 0 || (l?.kind === 'cross' && p.crossState === 1) || p.react !== 'none';
      p.stuckT = !waiting && hyp(p.bx - bx, p.bz - bz) < 0.02 * dt ? p.stuckT + dt : 0;
      p.x = p.bx + p.ox;
      p.z = p.bz + p.oz;
      p.y = p.by + p.air + (p.react === 'down' || p.react === 'getup' ? 0.06 : 0); // the lying pose dips a little below its feet
      anim(p, dt);
    }
    spread(dt);
    for (const p of peds) {
      if (!p.active) continue;
      p.seen = p.mode === 'zone' ? zoneSeen(zones[p.zone], p.x, p.y, p.z) : seenAt(p.x, p.y, p.z);
      p.unseenT = p.seen ? 0 : p.unseenT + dt;
    }
    for (let i = chats.length - 1; i >= 0; i--) if (!chats[i].members.length && !chats[i].open) chats.splice(i, 1), fixChatIdx(i);
    for (const c of chats) if (c.open && time > c.endT) c.open = false;
    passRemark(dt);
    population(dt);
  }
  function fixChatIdx(removed: number) {
    for (const p of peds) if (p.chat > removed) p.chat--;
  }

  return {
    nav,
    peds,
    carts,
    ownCarts, // no map carts: pedestrians.ts draws these
    stats,
    barks,
    claims,
    update,
    // City.setDensity (the FTUE runs with no traffic): fewer people too, but never empty sidewalks. Surplus
    // people leave only out of sight (population()).
    setDensity(mul: number) {
      density = Math.max(mul, 0.35);
    },
    // The player's horn at (x, z), car facing `heading` (0 = +Z). S7: people ahead react (glare, step back, bark).
    honk,
    reset(x: number, z: number, clock01 = 0) {
      px = x;
      pz = z;
      clock = clock01;
      nav.refresh();
      shops = null;
      nearX = Infinity;
      refreshNear();
      district = districtAt(x, z);
      for (const p of peds) if (p.active) deactivate(p);
      chats.length = 0;
      for (const c of carts) c.queue = [];
      for (let k = 0; k < VENDOR_MAX; k++) vendors(true);
      for (let k = 0; k < seatedMax + WAITER_MAX; k++) plaza(true);
      zonesTick();
      zones.forEach((z, zi) => {
        z.n = 0;
        for (let k = 0; k < z.want * 3 && z.n < z.want; k++) trySpawnZone(zi, true);
      });
      for (let k = 0; k < ESNAF_MAX; k++) esnafTick(true);
      const all = target();
      const want = Math.max(Math.round(all * ZONE_STREET_MIN), all - zoneWantSum);
      for (let k = 0; k < want * 3 && peds.filter((p) => p.active && p.vendor < 0 && !p.kid && p.mode !== 'fixed' && p.mode !== 'zone').length < want; k++) trySpawn(true);
      // pre-roll so nobody starts frozen mid-step
      for (const p of peds) if (p.active) p.seen = false;
    },
  };
}
