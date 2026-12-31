import type {
  CarSample,
  DecisionOutcome,
  EdgeId,
  LineId,
  NavCommand,
  NavEvent,
  NavFork,
  NavScript,
  NavView,
  Navigator,
  NodeId,
  Persona,
  Place,
  RoadPos,
  SayOptions,
  ShiftModifiers,
  TargetKind,
  Turn,
  Voice,
  YoldasMood,
  LieKind,
} from './types';
import { BASE_MODIFIERS } from './types';
import { settings } from '../settings';
import { getLang, tx } from './lang';
import { CONF_PERCENT, PRECISE_DIST, distText } from './lines';
import { seededRandom } from './shift';
import { exitDir, setback, type WorldGraph } from '../world/roadGraph';
import { YOLDAS_LINES } from './yoldasLines';
import { createMood, type MoodCause } from './yoldas/mood';
import { bestExit, exitCost, plan, turnsInside, type RoutePos } from './route';
import { TIE, awayFromTarget, lateDoor, pickDecoy, rollDoor, rollLie, routeJunctions, turnLie, type LieCtx, type SideTrap } from './yoldas/lies';
import { pickTell, stammerChance, tellChance, tellLine, type Tell } from './yoldas/tells';
import { crossShiftLine, loadMemory, saveMemory } from './yoldas/memory';
import { createJokes, type Joke } from './yoldas/jokes';
import { hyp } from '../hyp';
import { careerShifts } from './progression';
import { knownRoads, learnRoad } from './week';

// Lies are rolled per junction (yoldas/lies.ts); merge and the user comments keep their own rules below.
// Crowdsourced Routes: share of junctions answered by a user comment, and how often the comment is wrong.
const CROWD_SHARE = 1 / 3;
const CROWD_STRAIGHT = 0.4; // of those at a "go straight"
const CROWD_WRONG = 0.4;
const CROWD_WRONG_GAP = 45; // s between wrong comments: one costs a detour, one after another a trip in circles
// Merge Update: the lying persona makes up for the honest one.
const MERGE_LIE_MUL = 2;
const FIRST_LIE_MUL = 10;
// Driving time without a lie after which the next junction that allows one gets it.
const DRY_SPELL = 60; // s
const NO_LIE_AHEAD = 120; // m: a junction already found honest and this far off is not worth waiting out, the one after it is too late
// The first shift of a career opens with a lie into a painted wall (firstShift.ts); until then, for this long, no other.
const OPENING_FOR = 75; // s
// Premium Trial: perfect for this long (driving time with a target), then every n-th junction call is locked.
const PREMIUM_FREE = 60;
const PREMIUM_LOCK_EVERY = 3;
// Confessor: how often she owns up, and how long she bears it (s) before she does.
const CONFESS_CHANCE = 0.8;
const CONFESS_AFTER = 2.5;
const VIEW_CHANCE = 0.2; // Scenic Route: a word on the view after an honest turn too
// Battery 5 %: s of driving between complaints, the first one early.
const BATTERY_FIRST = 8;
const BATTERY_EVERY: [number, number] = [35, 60];
// Silent Mode: the arrow only shows this close to the junction.
const SILENT_ARROW_DIST = 25;
// Confidence Meter (values from CONF_PERCENT): honest calls claim CONF_TRUE_MIN..99 %, lies often a cocky
// CONF_COCKY+, otherwise anything below CONF_LIE_MAX. Now and then any number at all, so none of them proves anything.
const CONF_ANY = 0.15;
const CONF_TRUE_MIN = 55;
const CONF_LIE_COCKY = 0.4;
const CONF_COCKY = 97;
const CONF_LIE_MAX = 90;
// Memory: "last time you didn't trust me here".
const MEMORY_LINE_CHANCE = 0.7;
const DETOUR_SKIP_SHARE = 0.35; // of the "caught" lines after skipping her long way round
const VIA_AD_DIST = 16; // m from the sponsor before the ad plays
// Glitch tell: the phone flickers for GLITCH_LEN out of every GLITCH_PERIOD seconds until the command changes.
const GLITCH_LEN = 1.4;
const GLITCH_PERIOD = 2.5;
const GLITCH_FLICKER = 0.09;
// After following a lie into an undiscovered fake street the arrow keeps pointing ahead (and the decision is held
// back) until the blocker is this close or hit, so the player actually gets to see the gag. The blocker is only
// ~15 m past the junction mouth (50 m blocks), so this is short enough that the car really gets there.
const REVEAL_DIST = 8;
// An exit counts once the car is this far past the junction box and moving along the new street.
const EXIT_DEPTH = 2;
const EXIT_DOT = 0.5;
const GUESS_DOT = 0.85; // heading and position both this aligned with an exit = visibly taking it
const PRECISE_HOLD = 4; // s the phone shows the exact number that was spoken
const SIGH_COOLDOWN = 10;
const REVERSING = -0.5; // cos between nose and motion: below this the car goes backwards
const FLIP_HOLD = 0.6;
// Turning back only counts once the car has really lost this much ground along the street: heading alone flips
// on every swerve across an open square, where travel and street direction are unrelated.
const FLIP_BACK = 6;
const DIR_MIN_SPEED = 1.5;
const OFF_LOST = 2;
// Off the street zones (meydan plaza, quay promenade, a pavement shortcut) but this close to a street's centre
// line the car is not lost. It stays on the street it was on (open squares sit between several streets and
// hopping between them thrashed the arrow) until it has passed the junction ahead or is much nearer a street leaving it.
const WIDE_REACH = 40;
const WIDE_CUT = 2;
const WIDE_END = 0.5; // m: projection this close to the street's end = level with the junction
const RECALC_SHOW = 1.5;
const FAKE_HIT_RADIUS = 9;
const FAKE_HIT_IMPACT = 3;
const FAKE_HIT_COOLDOWN = 2;
// A fake street counts one hit per visit: reversing out or pushing against the blocker re-arms nothing until the
// car is this far from it.
const FAKE_HIT_REARM = 25;
const IGNORE_LINE_CHANCE = 0.9;
const CATCH_FRESH = 7; // s her answer to a lie seen through or a call ignored may wait: after the next call it still belongs to it
const SPITE_WON_SHARE = 0.35; // of the "you fell for it" lines after a wrong road out of spite
const FELL_AT_BLOCKER = 0.4; // chance she talks about her cut at the closed road instead of making excuses
const FOLLOW_LINE_CHANCE = 0.15;
// Happy YOLDAŞ: an insider call (guaranteed true) at most once per delivery, and a warning before an unknown fake.
const INSIDER_CHANCE = 0.3;
const FAKE_WARN_DIST = 15;
const DOOR_REACH = 8; // m from the wrong-door decoy that counts as having been fooled
const MOOD_LINE_TTL = 10;
const XS_LINE_TTL = 6;
const TROUBLE_CHANCE = 0.25; // shifts she starts angry over trouble of her own
const TROUBLE_LINE_TTL = 15; // s: it explains her mood, so it waits for the slot
const SIGH_AFTER = 3;
// The next command waits for YOLDAŞ's previous line to finish, unless the intersection is already close.
const QUIET_AFTER_LINE = 2;
// The excuse often queues behind the pickup line (critical); valid() already drops it once the junction is passed.
const DETOUR_WHY_TTL = 8; // s
const QUIET_AFTER_FAKE_HIT = 2.5;
const QUIET_BEFORE_FAKE_HIT = 1.5; // s: "turn back" is not said ahead of the crash it is about
// Must-hear punchlines (crash, spite, wrong door) wait for the slot at most this long, then they are out of context.
const PUNCHLINE_FRESH = 8; // s
// A stalled frame (tab switch) must not age waiting punchlines past PUNCHLINE_FRESH in one step.
const MAX_CLOCK_STEP = 0.25; // s
// Lines are fitted in so that the next call can start this long before its junction…
const CALL_LEAD = 2.5; // s
// …and one that takes a little longer after all is still let finish until this long before it.
const CALL_LATEST = 1.6; // s
const UTURN_HOLD = 2.5; // s a U-turn call waits for that at most…
const DEAD_END_HOLD = 4; // …and s before a closed road, where nothing else is coming up
const AFTER_UTURN = 3.5; // s before the next call, about
// For judging whether a line fits before the next call: a car just pulling out will soon drive this fast.
const TALK_SPEED = 11; // m/s
const TALK_ACCEL = 4; // m/s²
const PASSED_PLACE = 6; // m past the destination before "arrive" becomes "U-turn"
const ETA_MIN_SPEED = 2; // m/s: a crawling car still counts as approaching the junction (voice chatter hold)
// Call pacing: back-to-back calls on short blocks sounded like a robot reading a list. A call waits NAV_GAP after the
// last spoken one unless its junction is due within NAV_DUE_ETA (then it is what matters now and goes at once).
// Closer than NAV_LATE_ETA the car is already turning: the arrow covers it, the voice would only be noise.
const NAV_GAP = 3.5; // s
const NAV_DUE_ETA = 3; // s
const NAV_LATE_ETA = 0.8; // s
const HONEST_STRAIGHT = 0.4; // of the honest "go straight" calls at a fork are said aloud
const NAV_LEAD = 3.2; // s of warning before a junction, whatever the speed: 40 m is nothing at 70 km/h
const UTURN_WAIT = 3.5; // s the player has to start the U-turn before a close junction gets its call instead
const UTURN_REACT = 2; // s from her word to the wheel: a U-turn that no longer fits in what is left of the street is not asked for
const UTURN_NEAR = 8; // m: closer than this the place to turn round is simply here
const TURN_SEEN = 40; // m driven on after a "turn back" that was a lie: the player does not believe it
const TURN_JOKE = 1; // s after a U-turn for nothing before she asks for the one back: her line about it goes first
const TURN_SLOW = 6; // m/s: below this the car may be about to turn round after all
const UTURN_SAYS = 2; // U-turns asked for aloud on one leg while the player drives on; after that only the arrow shows them
// Two turns this close (junction to junction along the called exit) go out as one call: "Sağa dön." + "Hemen ardından
// sola." The second junction's lie roll is made early so the merged half can carry a lie; a tell there skips the merge.
const MERGE_DIST = 45; // m

interface Cmd {
  pub: NavCommand;
  ein: EdgeId; // street its junction is reached along
  costs: Map<EdgeId, number>;
  bestCost: number;
  trap: SideTrap | null; // this call only leads to the side street of a closed road
  excuse: boolean; // a made-up reason follows the call
  sameTurn: EdgeId[]; // other exits the same call could mean ("right" with two streets on the right)
  line: LineId;
  joke: Joke | null; // the line is a voice update's own take
  mute: boolean; // nothing is said: her line for it was heard too recently
  aloud: boolean; // a plain "go straight" that is said
  opts: SayOptions;
  spoken: boolean;
  glitch: boolean;
  preciseText: string | null; // precise tell: the distance as spoken, shown on the phone for PRECISE_HOLD
  locked: boolean; // Premium Trial: no direction shown
  memLine: LineId | null; // said right after the command
  kind: LieKind | null; // lie this command tells
  // Plain bends between the car and the junction (or door) the call is for: the streets after the current one, and the
  // metres of each that will be driven.
  bends: { edge: EdgeId; length: number }[];
  uturn: boolean; // turn round in this street (not: a dead end)
  turnAt: number; // where it first fits, m from the street's a end
  fork: NavFork | null;
  street: string | null;
  bend: NavView['bend'];
  unsure: boolean; // "straight on" that is not obvious
  preSaid: Cmd | null; // already said as the second half of this earlier call (merged call)
}

interface Roll {
  n: NodeId; ein: EdgeId; meant: EdgeId; tell: Tell | null; crowd: boolean; persona: Persona;
  kind: LieKind | null; trap: SideTrap | null; insider: boolean; stammer: boolean; aloud: boolean;
}

const NO_VIEW: Omit<NavView, 'mood' | 'dest' | 'car'> = { icon: 'none', distance: null, distanceText: null, glitch: false, target: null };

type Dir = 'left' | 'right' | 'straight';
const isDir = (t: Turn): t is Dir => t !== 'uturn';

// held(): voice.ts VoiceHold, a cutscene is playing. left(): s of the line now playing that a call should let finish.
// Both optional so headless stubs need not provide them.
export function createNavigator(graph: WorldGraph, voice: Voice & { held?(): boolean; left?(): number }, rand: () => number = Math.random): Navigator {
  let rnd = rand; // Daily Route swaps in a seeded stream
  let mods: ShiftModifiers = BASE_MODIFIERS;
  let script: NavScript | null = null;
  let firstLinePending = false;
  let target: Place | null = null;
  let targetKind: TargetKind | null = null;
  let targetRide = false; // a passenger ride: arrivals skip the package handover lines
  const discovered = new Set<EdgeId>();
  let fakeSig = ''; // fake edge ids of the layout `discovered` belongs to
  let via: Place | null = null; // Sponsored Route waypoint still ahead
  let adAt: Place | null = null; // sponsor whose ad plays when the car is close
  // FTUE scripts keep the session deterministic; a sponsor waypoint alone does not.
  const scripted = () => script !== null && !script.via;
  let daily = false; // above the mood, which asks for it as it is made
  const mood = createMood(() => settings.alwaysFurious && !scripted() && !daily);
  let moodShown: YoldasMood = mood.level();
  const mem = loadMemory();
  let xsPending = false; // cross-shift line still to say at this shift's first pickup
  const shiftLies = { followed: 0, dodged: 0 };
  let closest = Infinity; // route metres to the target from the nearest junction called on this leg
  let uturnsIgnored = 0; // on this leg
  let uturnAt = 0; // clock of the U-turn call
  let uturnFrom = 0; // progress() where a made-up one was said
  let fooled: EdgeId | null = null; // street the player has just turned round in for nothing
  let stretched: EdgeId | null = null; // street already looked at for a way to end a long honest stretch
  let droveOn: EdgeId | null = null; // street she wanted the car to turn round in, and it did not
  let trap: SideTrap | null = null; // the player is on the side street of a closed road she is leading into
  let career = false; // a career shift is being driven: closed roads found now stay known for the week
  let leg: 'none' | 'pickup' | 'dropoff' = 'none';
  // Wrong door: routing aims at the decoy until the car reaches it (decoy null afterwards).
  let door: { real: Place; decoy: Place | null } | null = null;
  let insiderRolled = false;
  let carHeading = 0;
  let carSpeed = 0;
  let navAt = -Infinity; // clock the last direction call was handed to the voice
  let enteredFake: { edge: EdgeId; followed: boolean } | null = null;
  const memory = new Map<NodeId, 'right' | 'wrong'>(); // last distrust at a junction: right = dodged a lie
  let premiumT = 0;
  let premiumCalls = 0;
  let lieDue = true; // no lie yet this shift
  let dry = 0; // s of driving since the last lie
  let driven = 0; // s of driving this shift
  const jokes = createJokes();
  let confessIn = -1; // s until the confession, < 0 = nothing to admit
  let batteryIn = BATTERY_FIRST;
  let persona: Persona = 'a';
  let liar: Persona = 'b';

  let edge: EdgeId | null = null; // last edge the car was on
  let exitNode: NodeId | null = null; // node the car entered and has not left into an edge yet
  let carX = 0;
  let carZ = 0;
  let carT = 0; // position along `edge`
  let offTime = 0;
  let flipTime = 0;
  let bestProg = 0; // most metres made along `edge` toward `upcoming` since the command was issued
  // Exit the car is visibly taking at the junction it is in or just leaving, before the exit commits: the phone
  // already counts down to the next call instead of up from the junction behind.
  let passing: { node: NodeId; exit: EdgeId } | null = null;

  let upcoming: NodeId | null = null;
  let cmd: Cmd | null = null;
  let needResolve = false;
  let recalcs = 0;
  let recalcShow = 0;
  let glitchTime = -1;
  let quiet = 0;
  let fakeQuiet = 0;
  let fakeCooldown = 0;
  let struck: EdgeId | null = null; // fake street hit on this visit
  let preciseHold = 0;
  let sighCooldown = 0;
  let hidden: EdgeId | null = null; // fake street whose dead end is not revealed yet
  let heldOutcome: { outcome: DecisionOutcome; node: NodeId } | null = null;
  let events: NavEvent[] = [];
  let carry: NavEvent[] = []; // raised outside update(), handed out by the next one
  // Lie roll of the current node visit: recalcs and re-resolves reuse it instead of rolling again.
  let roll: Roll | null = null;
  // The next junction's roll, made early for a merged call; taken over (with the events it held back) on arrival.
  let ahead: (Roll & { events: NavEvent[] }) | null = null;
  // Second half of the call just spoken: the junction it covers and what it said there.
  let merged: { from: Cmd; n: NodeId; ein: EdgeId; said: NavCommand['said']; side: 'left' | 'right' | null } | null = null;

  const incident = (e: EdgeId, n: NodeId) => graph.edges[e].a === n || graph.edges[e].b === n;

  // Distance from (x, z) to edge e's centre line and the arc-length fraction of the nearest point.
  function project(e: EdgeId, x: number, z: number): { d: number; t: number } {
    const { pts, cum, length } = graph.edges[e];
    let d = Infinity;
    let s = 0;
    for (let i = 1; i < pts.length; i++) {
      const p = pts[i - 1], q = pts[i];
      const dx = q[0] - p[0], dz = q[2] - p[2];
      const l2 = dx * dx + dz * dz;
      const u = l2 > 0 ? Math.min(Math.max(((x - p[0]) * dx + (z - p[2]) * dz) / l2, 0), 1) : 0;
      const di = hyp(p[0] + dx * u - x, p[2] + dz * u - z);
      if (di < d) {
        d = di;
        s = cum[i - 1] + u * (cum[i] - cum[i - 1]);
      }
    }
    return { d, t: s / length };
  }

  // Street position for a car out on an open square or the promenade, null when it is really lost (which shows
  // Recalculating for as long as it lasts).
  function wideLocate(x: number, z: number): RoadPos | null {
    const nearest = (ids: Iterable<EdgeId>): RoadPos | null => {
      let pos: RoadPos | null = null;
      let bestD = WIDE_REACH;
      for (const id of ids) {
        const p = project(id, x, z);
        if (p.d < bestD) {
          pos = { kind: 'edge', edge: id, t: p.t };
          bestD = p.d;
        }
      }
      return pos;
    };
    const all = () => nearest(graph.edges.map((e) => e.id));
    if (edge === null) return all();
    const keep = project(edge, x, z);
    // Onward: the streets leaving the junction ahead, so passing it out here still counts as taking an exit.
    const ids = upcoming !== null && incident(edge, upcoming) ? graph.nodes[upcoming].edges.filter((id) => id !== edge) : [];
    // Only once the car is level with the junction or past it, or (a corner cut across a square) at most half as
    // far from the onward street: a looser rule hopped street to street round a square.
    const atEnd = upcoming !== null && (graph.edges[edge].b === upcoming ? keep.t : 1 - keep.t) > 1 - WIDE_END / graph.edges[edge].length;
    const onward = nearest(ids);
    if (onward?.kind === 'edge' && (atEnd || keep.d > WIDE_CUT * project(onward.edge, x, z).d)) return onward;
    // Deep in a square, out of the street's reach but not lost: hold it until the car rejoins a street.
    return keep.d < WIDE_REACH || all() ? { kind: 'edge', edge, t: keep.t } : null;
  }

  // Metres along edge e from its far end toward node n (grows as the car nears n).
  const progress = (e: EdgeId, n: NodeId) => (graph.edges[e].b === n ? carT : 1 - carT) * graph.edges[e].length;

  // Backing up or thrown back by a crash, the car still faces the way it will drive on.
  function travelDir(car: CarSample): [number, number] {
    const v = hyp(car.vx, car.vz);
    const [hx, hz] = [Math.sin(car.heading), Math.cos(car.heading)];
    return v > DIR_MIN_SPEED && car.vx * hx + car.vz * hz > REVERSING * v ? [car.vx / v, car.vz / v] : [hx, hz];
  }

  // End of edge `e` the car (at carT) is moving toward, or null when moving across it.
  function towardEnd(e: EdgeId, car: CarSample): NodeId | null {
    const ed = graph.edges[e];
    const at = graph.sample(e, carT);
    const [dx, dz] = travelDir(car);
    const d = dx * at.dirX + dz * at.dirZ;
    if (Math.abs(d) < 0.3) return null;
    return d > 0 ? ed.b : ed.a;
  }

  // Incident edge the car most likely arrived along.
  function entryEdge(n: NodeId, car: CarSample): EdgeId {
    const node = graph.nodes[n];
    const [dx, dz] = travelDir(car);
    let best = node.edges[0];
    let bestDot = -Infinity;
    for (const e of node.edges) {
      const u = exitDir(graph, e, n);
      const dot = -dx * u.x - dz * u.z; // arriving along e is the reverse of leaving along it
      if (dot > bestDot) {
        bestDot = dot;
        best = e;
      }
    }
    return best;
  }

  function react(id: LineId, opts: SayOptions = {}) {
    if (mods.phoneDead) return;
    voice.say(id, { priority: 'react', ...opts });
    quiet = QUIET_AFTER_LINE;
  }

  const premiumPerfect = () => mods.premium && premiumT < PREMIUM_FREE;
  const angry = () => mood.level() >= 2;
  // Where the rolled lies (and the wrong door) may happen at all.
  const liesOn = () => !scripted() && !mods.phoneDead && !premiumPerfect() && !mods.merge;
  // Modifiers whose own voice replaces the mood lines.
  const flavoured = () => mods.crowd || mods.merge || mods.teyzeVoice || mods.oldMap || mods.confidence || mods.rhyme;
  // Routing aim: the wrong-door decoy until reached, else the real place (Sponsored Route adds `via` in issue()).
  const dest = () => door?.decoy ?? target;
  const chanceMul = () => mods.lieChanceMul * (mods.merge ? MERGE_LIE_MUL : 1);
  // An update about her lies shows itself early: the shift's first lie comes at (almost) the first chance.
  const firstLieMul = () => (lieDue && (mods.lieChanceMul >= 2 || mods.confessor || mods.scenic || mods.merge) ? FIRST_LIE_MUL : 1);
  const wallDue = () => career && careerShifts() === 0 && !mem.opened;
  const opensWith = (x: EdgeId) => wallDue() && graph.edges[x].blocker === 'mural';
  const lieCtx = (place: Place, nearer: boolean): LieCtx => ({
    graph, place, discovered, mood: mood.level(), chanceMul: chanceMul() * firstLieMul(), scenic: mods.scenic,
    sure: dry >= DRY_SPELL || mods.alwaysLie, far: dry >= DRY_SPELL && nearer, wall: wallDue(), hush: wallDue() && driven < OPENING_FOR,
  });

  // Mood changes are frozen during the scripted FTUE.
  function feel(cause: MoodCause) {
    if (!scripted()) mood.apply(cause);
  }

  let clock = 0; // s of navigator time
  let answers = 0; // to the player's disobedience: only the latest is still worth saying
  let crowdWrongAt = 0; // on it: no wrong user comment before

  function syncMood() {
    const l = mood.level();
    if (l === moodShown) return;
    events.push({ type: 'mood', level: l, prev: moodShown });
    voice.setMood(l);
    react(`${l > moodShown ? 'mood_up' : 'mood_down'}_${l}` as LineId, { topic: 'mood', ttl: MOOD_LINE_TTL, valid: () => mood.level() === l });
    moodShown = l;
  }

  // Takes the level over without a word about it (a new shift, the first lesson).
  function adoptMood() {
    const l = mood.level();
    carry.push({ type: 'mood', level: l, prev: moodShown });
    voice.setMood(l);
    moodShown = l;
  }

  const moodDir = (said: Dir, m: YoldasMood): LineId => (m ? (`md_${said}_${m}` as LineId) : `dir_${said}`);
  const uturnLine = (): LineId => (mood.level() ? (`md_uturn_${mood.level()}` as LineId) : 'dir_uturn');
  const arriveLine = (side: 'left' | 'right'): LineId =>
    mood.level() ? (`md_arrive_${side}_${mood.level()}` as LineId) : side === 'left' ? 'dir_arrive_left' : 'dir_arrive_right';

  function startDelivery() {
    insiderRolled = false;
    door = null;
  }

  function getAngry() {
    mood.trouble();
    const l = mood.level();
    events.push({ type: 'mood', level: l, prev: moodShown });
    voice.setMood(l);
    moodShown = l;
  }

  // The first line of a shift: her own trouble, or what she remembers of the last one.
  function greet() {
    xsPending = false;
    if (career && careerShifts() > 0 && rnd() < TROUBLE_CHANCE) {
      getAngry();
      return react('morning_trouble', { ttl: TROUBLE_LINE_TTL });
    }
    const xs = crossShiftLine(settings.alwaysFurious ? { ...mem, lastEndLevel: 3 } : mem);
    if (xs) react(xs, { ttl: XS_LINE_TTL });
  }

  function startDropoff(place: Place) {
    if (leg === 'dropoff') {
      if (door && door.real !== place) door = null; // the address changed: the decoy belonged to the old one
      return;
    }
    if (leg === 'none') startDelivery();
    leg = 'dropoff';
    if (!liesOn() || mods.scenic || !rollDoor(chanceMul(), rnd)) return;
    const decoy = pickDecoy(graph, place, rnd);
    if (!decoy) return;
    door = { real: place, decoy };
    carry.push({ type: 'lie', kind: 'door', node: -1 });
  }

  function fakeSignature(): string {
    return graph.edges.filter((e) => e.fake).map((e) => e.id).join(',');
  }

  function lineFor(said: Turn, tell: Tell | null, opts: SayOptions, crowd: boolean, insider: boolean, stammer: boolean, act: boolean): LineId | Joke {
    if (said === 'uturn') return uturnLine();
    const m = mood.level();
    if (tell === 'hesitate') opts.hesitant = true;
    const told = tell ? tellLine(said, tell, m) : null;
    if (told) return told;
    if (crowd) return jokes.rested([`crowd_${said}`], clock, rnd) ?? moodDir(said, m);
    if (mods.merge && opts.persona === 'b') return jokes.second(said, clock, rnd) ?? `dir_${said}`;
    if (insider) return `ins_${said}`;
    const joke = act ? jokes.direction(mods, said, m >= 2, clock, rnd) : null;
    if (joke) return joke;
    if (stammer) return `stam_${said}`;
    return moodDir(said, m);
  }

  // Confidence Meter: a number that leans true but lies too.
  function confidence(isLie: boolean): number {
    if (rnd() < CONF_ANY) return CONF_PERCENT[Math.floor(rnd() * CONF_PERCENT.length)];
    const cocky = isLie && rnd() < CONF_LIE_COCKY;
    const pool = CONF_PERCENT.filter((p) => (!isLie ? p >= CONF_TRUE_MIN && p < 100 : cocky ? p >= CONF_COCKY : p < CONF_LIE_MAX));
    return pool[Math.floor(rnd() * pool.length)];
  }

  // The FTUE's first line ends in "continue straight", so it can only stand in for a straight call. Before a turn it
  // plays on its own as the welcome (the car does drive straight up to the junction) and the turn keeps its call.
  function firstLineReplaces(said: NavCommand['said']): boolean {
    firstLinePending = false;
    if (said === 'straight') return true;
    voice.say(script!.firstLine!, { priority: 'nav' });
    return false;
  }

  function setCmd(pub: NavCommand, costs: Map<EdgeId, number>, bestCost: number, line: LineId, opts: SayOptions) {
    if (firstLinePending && script?.firstLine && firstLineReplaces(pub.said)) {
      line = script.firstLine;
      opts = {};
    }
    firstLinePending = false;
    cmd = { pub, ein: pub.meantEdge!, costs, bestCost, line, joke: null, mute: false, aloud: false, opts, spoken: false, glitch: pub.tell === 'glitch', preciseText: null, locked: false, memLine: null, kind: null, trap: null, excuse: false, sameTurn: [], bends: [], uturn: false, turnAt: 0, fork: null, street: null, bend: null, unsure: false, preSaid: null };
    glitchTime = -1;
    events.push({ type: 'command', command: pub });
  }

  function exitCosts(n: NodeId, ein: EdgeId, place: Place) {
    let exits = graph.nodes[n].edges.filter((x) => x !== ein);
    if (!exits.length) exits = [ein];
    const costs = new Map<EdgeId, number>();
    let best = exits[0];
    let bestCost = Infinity;
    for (const x of exits) {
      const c = exitCost(graph, n, x, place);
      costs.set(x, c);
      if (c < bestCost) {
        bestCost = c;
        best = x;
      }
    }
    // Not into the turn the player has just mixed up, if there is another way: her call is still the honest one.
    const round = graph.avoid?.node === n && graph.avoid.ein === ein ? bestExit(graph, n, ein, place) : null;
    if (round !== null && round !== best) [best, bestCost] = [round, costs.get(round)!];
    return { exits, costs, best, bestCost };
  }

  function turnFrom(n: NodeId, ein: EdgeId): (x: EdgeId) => Turn {
    return (x) => (x === ein ? 'uturn' : graph.calls.arm(n, ein, x).turn);
  }

  // The junction a car driving along ein to n has to be told about: nobody needs a call for a plain bend.
  function pastBends(n: NodeId, ein: EdgeId, place: Place) {
    const bends: Cmd['bends'] = [];
    while (graph.nodes[n].edges.length === 2 && bends.length < 20) {
      const x = graph.nodes[n].edges.find((e) => e !== ein)!;
      const e = graph.edges[x];
      if (e.fake || turnsInside(graph, n, x, place)) break;
      const door = place.edge === x;
      bends.push({ edge: x, length: door ? (n === e.a ? place.t : 1 - place.t) * e.length : e.length });
      ein = x;
      n = graph.other(x, n);
      if (door) return { n, ein, bends, door };
    }
    return { n, ein, bends, door: false };
  }

  // The junction as the phone draws it, mirrored along with her words by the left/right swap.
  function forkOf(n: NodeId, ein: EdgeId, meant: EdgeId): NavFork {
    const angle = (x: EdgeId) => Math.round(graph.calls.arm(n, ein, x).angle) * (mods.swapLeftRight ? -1 : 1);
    return { way: angle(meant), arms: graph.nodes[n].edges.filter((x) => x !== ein && x !== meant).map(angle) };
  }

  const swapped = (t: Turn): Turn => (!mods.swapLeftRight ? t : t === 'left' ? 'right' : t === 'right' ? 'left' : t);

  // Lie (or the delivery's one insider roll) at junction n; the lie event goes to `out`. led: the side street she has
  // just sent the car down, if any.
  function truthRoll(n: NodeId, ein: EdgeId, place: Place, best: EdgeId, turnTo: (x: EdgeId) => Turn, out: NavEvent[], led: SideTrap | null) {
    let meant = best;
    let kind: LieKind | null = null;
    let next: SideTrap | null = null;
    let insider = false;
    let byCard = false;
    // Second half of a lie already told: into the closed road.
    if (led && led.node === n && led.ein === ein && !discovered.has(led.exit)) return { meant: led.exit, kind: 'fake' as const, trap: next, insider, byCard };
    // The final-approach rule is about the real door, also while routing to the wrong-door decoy.
    const route = routeJunctions(graph, n, ein, target ?? place);
    if (route[0]?.node === n) {
      // Still making up for the last wrong turn: honest until the car is nearer than ever, or lies feed on each other
      // and a trusting player circles for minutes. After a long honest stretch that is no danger any more.
      const nearer = route[0].dist < closest - TIE;
      const lie = nearer || dry >= DRY_SPELL ? rollLie(lieCtx(place, nearer), route, rnd) : null;
      if (nearer) closest = route[0].dist;
      if (lie) {
        meant = lie.exit;
        kind = lie.kind;
        next = lie.trap;
        lieDue = false;
        out.push({ type: 'lie', kind, node: n });
      } else if (mood.happy() && !insiderRolled && awayFromTarget(route) && isDir(turnTo(best))) {
        // One roll per delivery, at its first happy chance: a per-junction roll made it near-certain.
        insiderRolled = true;
        const r = rnd();
        insider = r < INSIDER_CHANCE * mods.insiderMul;
        byCard = insider && r >= INSIDER_CHANCE;
      }
    }
    return { meant, kind, trap: next, insider, byCard };
  }

  function tellRoll(said: Turn, kind: LieKind | null): { tell: Tell | null; stammer: boolean } {
    const m = mood.level();
    if (rnd() < tellChance(kind !== null, said, mods.tellChanceMul)) return { tell: pickTell(said, m, rnd), stammer: false };
    return { tell: null, stammer: isDir(said) && rnd() < stammerChance(m) };
  }

  // A plain honest "go straight" is mostly left to the arrow. At a fork some are said, or hearing one would mean a lie.
  const straightAloud = (isLie: boolean, exits: EdgeId[], turnTo: (x: EdgeId) => Turn) =>
    isLie || (exits.filter((x) => turnTo(x) !== 'uturn').length > 1 && rnd() < HONEST_STRAIGHT);

  // Merged calls only where the plain direction voice speaks: no modifier voices, scripts or junk on the call.
  const mergeOff = () =>
    scripted() || flavoured() || mods.premium || mods.phoneDead || mods.betaVoice || !!via || !!adAt;

  // Second half for call c when the junction after it is within MERGE_DIST, else null.
  function mergeAhead(c: Cmd): LineId | null {
    if (mergeOff() || c.locked || c.memLine || c.excuse || c.pub.node < 0) return null;
    if (c.pub.said !== 'left' && c.pub.said !== 'right') return null;
    const n0 = c.pub.node;
    const x = c.pub.meantEdge;
    if (x === null) return null;
    const e = graph.edges[x];
    const place = dest();
    if (!place || e.fake) return null;
    const next = graph.other(x, n0);
    if (place.edge === x) {
      const along = (n0 === e.a ? place.t : 1 - place.t) * e.length;
      if (along > MERGE_DIST) return null;
      const side = ((place.side === 1) === (next === e.b)) !== mods.swapLeftRight ? 'left' : 'right';
      merged = { from: c, n: next, ein: x, said: 'arrive', side };
      return `then_arrive_${side}`;
    }
    if (turnsInside(graph, n0, x, place)) return null;
    const { n, ein, bends, door } = pastBends(next, x, place);
    if (door || bends.reduce((m, b) => m + b.length, e.length) > MERGE_DIST || memory.has(n)) return null;
    const { best, bestCost } = exitCosts(n, ein, place);
    if (bestCost === Infinity) return null;
    const turnTo = turnFrom(n, ein);
    // A call said again (recalc at the same junction) keeps the roll it already made there.
    if (!ahead || ahead.n !== n || ahead.ein !== ein) {
      const evs: NavEvent[] = [];
      const { meant, kind, trap: next, insider, byCard } = liesOn()
        ? truthRoll(n, ein, place, best, turnTo, evs, c.trap)
        : { meant: best, kind: null, trap: null, insider: false, byCard: false };
      const r = insider || opensWith(meant) ? { tell: null, stammer: false } : tellRoll(swapped(turnTo(meant)), kind);
      if (insider) evs.push({ type: 'insider', node: n, card: byCard });
      ahead = { n, ein, meant, tell: r.tell, crowd: false, persona, kind, trap: next, insider, stammer: r.stammer, aloud: straightAloud(kind !== null, graph.nodes[n].edges.filter((y) => y !== ein), turnTo), events: evs };
    }
    const a = ahead;
    const said = swapped(turnTo(a.meant));
    // A tell must be heard as itself: such a junction gets its own call (the roll stays).
    if (a.tell || a.stammer || a.insider || (said !== 'left' && said !== 'right')) return null;
    merged = { from: c, n: next, ein: x, said, side: null };
    return `then_${said}`;
  }

  // A long honest stretch, and the junction ahead (n along ein) has no wrong road to end it with: she makes the player
  // turn round for nothing, or near the end takes the wrong door for the right one.
  function stretchLie(n: NodeId, ein: EdgeId, pos: RoutePos, place: Place): boolean {
    const told = (r: Roll | null) => r !== null && r.n === n && r.ein === ein && (r === ahead || r.kind !== null);
    if (dry < DRY_SPELL || stretched === pos.edge || !liesOn() || chanceMul() <= 0 || wallDue() || via || told(ahead) || told(roll)) return false;
    stretched = pos.edge;
    const route = routeJunctions(graph, n, ein, target ?? place);
    if (!route.length || route[0].dist >= closest + NO_LIE_AHEAD) return false; // still making up for the last one
    const ctx = lieCtx(place, route[0].dist < closest - TIE);
    const rolled = roll !== null && roll.n === n && roll.ein === ein && (cmdDistance() ?? 0) > NO_LIE_AHEAD;
    if (!rolled && rollLie(ctx, route, () => 0)) return false;
    const real = leg === 'dropoff' && !door && !mods.scenic && lateDoor(route) ? target : null;
    const decoy = real && pickDecoy(graph, real, rnd);
    if (decoy) {
      door = { real, decoy };
      roll = ahead = null; // made on the way to the real one
      dry = 0;
      events.push({ type: 'lie', kind: 'door', node: -1 });
      issueCmd(pos.toward, pos.edge);
      return true;
    }
    const s = turnLie(ctx, pos);
    if (s === null) return false;
    setCmd({ node: -1, said: 'uturn', meantEdge: pos.edge, isLie: true, tell: null, arriveSide: null }, new Map(), 0, uturnLine(), {});
    if (cmd) [cmd.uturn, cmd.turnAt] = [true, s];
    dry = 0;
    lieDue = false;
    events.push({ type: 'lie', kind: 'detour', node: -1 });
    return true;
  }

  // The player turned round for nothing, or drove on. One she never got to say was no lie.
  function turnDecided(outcome: 'followLie' | 'dodgeLie', c: Cmd) {
    if (!c.spoken) {
      dry = DRY_SPELL;
      return;
    }
    if (outcome === 'followLie') {
      fooled = c.ein;
      fakeQuiet = Math.max(fakeQuiet, TURN_JOKE);
    }
    feel(outcome);
    countLie(outcome);
    events.push({ type: 'decision', outcome, node: -1 }, { type: 'lieExposed', kind: 'detour', caught: outcome === 'dodgeLie' });
    answer(outcome, 'detour');
  }

  // Command for node n, approached along edge ein; already spoken when it is the second half of a merged call.
  function issue(n: NodeId, ein: EdgeId) {
    const m = merged;
    merged = null;
    issueCmd(n, ein);
    if (!m || !cmd || m.n !== n || m.ein !== ein || cmd.pub.said !== m.said || (cmd.pub.arriveSide ?? null) !== m.side) return;
    cmd.spoken = true;
    cmd.preSaid = m.from;
    events.push({ type: 'told', command: cmd.pub });
  }

  function issueCmd(from: NodeId, street: EdgeId) {
    let [n, ein] = [from, street];
    upcoming = n;
    flipTime = 0;
    bestProg = incident(ein, n) ? progress(ein, n) : 0;
    hidden = null;
    if (via && via.edge === ein) {
      // On the sponsor's street: the ad plays on the way past, routing goes on to the real target.
      adAt = via;
      via = null;
    }
    const place = via ?? dest();
    if (!place) return;
    const e = graph.edges[ein];

    const { kind: should, s: turnAt, room } = plan(graph, { edge: ein, t: carT, toward: n }, place);
    if (should === 'turn' && droveOn !== ein && room > carSpeed * UTURN_REACT) {
      setCmd({ node: -1, said: 'uturn', meantEdge: ein, isLie: false, tell: null, arriveSide: null }, new Map(), 0, uturnLine(), {});
      if (cmd) [cmd.uturn, cmd.turnAt, cmd.spoken] = [true, turnAt, uturnsIgnored >= UTURN_SAYS];
      uturnAt = clock;
      return;
    }
    const past = should === 'ahead' ? { n, ein, bends: [], door: true } : pastBends(n, ein, place);
    if (past.door) {
      const left = ((place.side === 1) === (past.n === graph.edges[past.ein].b)) !== mods.swapLeftRight;
      const pub: NavCommand = { node: -1, said: 'arrive', meantEdge: past.ein, isLie: false, tell: null, arriveSide: left ? 'left' : 'right' };
      setCmd(pub, new Map(), 0, arriveLine(left ? 'left' : 'right'), { ctx: { ride: targetRide, handover: !targetRide && targetKind === 'dropoff' } });
      if (cmd) cmd.bends = past.bends;
      return;
    }

    // On a fake street heading for the blocker: the far node is unreachable, the only way on is back.
    if (e.fake && (n === e.b ? carT < e.blockerT : carT > e.blockerT)) {
      const pub: NavCommand = { node: -1, said: 'uturn', meantEdge: ein, isLie: false, tell: null, arriveSide: null };
      if (!discovered.has(ein) && blockerDist(ein) > REVEAL_DIST) {
        // Silent "straight" (the lie was already spoken); node -1 so it never produces a decision.
        hidden = ein;
        setCmd({ ...pub, said: 'straight' }, new Map(), 0, 'dir_straight', {});
        if (cmd) cmd.spoken = true;
        return;
      }
      return setCmd(pub, new Map(), 0, uturnLine(), {});
    }

    if (stretchLie(past.n, past.ein, { edge: ein, t: carT, toward: n }, place)) return;

    ({ n, ein } = past);
    const { exits, costs, best, bestCost } = exitCosts(n, ein, place);
    if (bestCost === Infinity) {
      // Only fake exits ahead (a dead end): never point into a blocker.
      const pub: NavCommand = { node: -1, said: 'uturn', meantEdge: ein, isLie: false, tell: null, arriveSide: null };
      return setCmd(pub, new Map(), 0, uturnLine(), {});
    }
    const turnTo = turnFrom(n, ein);
    if (ahead && ahead.n === n && ahead.ein === ein && !scripted()) {
      roll = ahead;
      events.push(...ahead.events);
    }
    ahead = null;

    let meant = best;
    let line: LineId | null = null;
    let tell: Tell | null = null;
    let isScripted = false;
    let forcedLines: { left: LineId; right: LineId } | null = null;
    const forced = script?.forced;
    const opts: SayOptions = {};
    const rolled = !scripted() && roll !== null && roll.n === n && roll.ein === ein && exits.includes(roll.meant);
    let crowd = false;
    let kind: LieKind | null = null;
    let next: SideTrap | null = null;
    let insider = false;
    let byCard = false;
    let stammer = false;
    let aloud = false;
    if (mods.merge) {
      // A re-issue at the same junction keeps the voice that made the call.
      persona = rolled && roll ? roll.persona : persona === 'a' ? 'b' : 'a';
      opts.persona = persona;
    }
    if (script && forced && forced.node === n && exits.includes(forced.exit)) {
      meant = forced.exit;
      forcedLines = forced.line;
      script = { ...script, forced: undefined };
      // The FTUE lie carries the two loudest tells so the hint that follows refers to something the player saw.
      tell = 'hesitate';
      opts.hesitant = true;
      isScripted = true;
    } else if (rolled && roll) {
      meant = roll.meant;
      tell = roll.tell;
      crowd = roll.crowd;
      kind = roll.kind;
      next = roll.trap;
      insider = roll.insider;
      stammer = roll.stammer;
      aloud = roll.aloud;
    } else if (!scripted()) {
      // Scripted sessions (FTUE) stay deterministic: no random lies or tells.
      const fresh = exits.filter((x) => graph.edges[x].fake && !discovered.has(x));
      const honestNow = mods.phoneDead || premiumPerfect() || (mods.merge && persona !== liar);
      if (!honestNow && mods.crowd && dry < DRY_SPELL && rnd() < CROWD_SHARE) {
        const detours = exits.filter((x) => !graph.edges[x].fake && (costs.get(x) ?? Infinity) > bestCost + TIE && turnTo(x) !== 'uturn');
        const wrong = [...fresh, ...detours];
        if (wrong.length && clock >= crowdWrongAt && rnd() < CROWD_WRONG) meant = wrong[Math.floor(rnd() * wrong.length)];
        const says = swapped(turnTo(meant));
        crowd = isDir(says) && (says !== 'straight' || rnd() < CROWD_STRAIGHT) && jokes.rested([`crowd_${says}`], clock, rnd) !== null;
        if (!crowd) meant = best;
        else if (meant !== best) crowdWrongAt = clock + CROWD_WRONG_GAP;
      } else if (mods.merge ? !honestNow : liesOn()) {
        ({ meant, kind, trap: next, insider, byCard } = truthRoll(n, ein, place, best, turnTo, events, trap));
      }
    }

    const isLie = (costs.get(meant) ?? Infinity) > bestCost + TIE;
    const said = swapped(turnTo(meant));
    // The scripted line names the direction, so it must be the one the arrow shows; otherwise the generic hesitant call.
    if (forcedLines && (said === 'left' || said === 'right')) line = forcedLines[said];

    // No tells on user comments, on the merged personas (the voice is the tell), on insider calls or while honesty is guaranteed.
    const act = !opensWith(meant); // the opening lie is a plain, calm call
    const tellsOff = !act || crowd || insider || mods.merge || premiumPerfect() || mods.phoneDead;
    if (!line && !scripted() && !rolled && !tellsOff) ({ tell, stammer } = tellRoll(said, kind));
    if (!rolled && !scripted()) aloud = straightAloud(isLie, exits, turnTo);
    if (!scripted()) roll = { n, ein, meant, tell, crowd, persona, kind, trap: next, insider, stammer, aloud };
    const words = line ?? lineFor(said, tell, opts, crowd, insider, stammer, act);
    if (insider && !rolled) {
      events.push({ type: 'insider', node: n, card: byCard });
    }
    const locked = !scripted() && mods.premium && !premiumPerfect() && ++premiumCalls % PREMIUM_LOCK_EVERY === 0;
    // A locked call designates nothing: node -1 keeps it out of the decisions.
    const pub: NavCommand = { node: locked ? -1 : n, said, meantEdge: meant, isLie: !locked && isLie, tell: locked || tell === 'excuse' ? null : tell, arriveSide: null };
    const nag = locked ? jokes.rested(['prem_locked'], clock, rnd) : null;
    const joke = locked ? nag : typeof words === 'string' ? null : words;
    setCmd(pub, costs, bestCost, locked ? 'prem_locked' : typeof words === 'string' ? words : words.id, locked ? {} : opts);
    if (!cmd) return;
    cmd.joke = joke;
    cmd.mute = locked && !nag;
    cmd.aloud = aloud;
    if (pub.isLie) dry = 0;
    cmd.locked = locked;
    cmd.kind = kind;
    cmd.trap = next;
    cmd.sameTurn = exits.filter((x) => x !== meant && graph.calls.alike(n, ein, meant, x));
    cmd.bends = past.bends;
    cmd.ein = ein;
    if (!locked && ein !== meant) {
      cmd.fork = forkOf(n, ein, meant);
      cmd.unsure = graph.calls.unsure(n, ein, meant);
      if (cmd.sameTurn.length) cmd.street = nameApart(meant, cmd.sameTurn);
      if (cmd.sameTurn.length && !cmd.street) cmd.bend = bendApart(meant, cmd.sameTurn, (x) => Math.abs(graph.calls.arm(n, ein, x).angle));
    }
    cmd.excuse = !locked && tell === 'excuse';
    if (isScripted) cmd.glitch = true;
    if (mods.confidence && !locked) cmd.opts.params = { p: confidence(isLie) };
    const mem = memory.get(n);
    if (mem && !scripted() && !locked && rnd() < MEMORY_LINE_CHANCE) {
      cmd.memLine = mem === 'right' ? 're_mem_right' : 're_mem_wrong';
      memory.delete(n);
    }
  }

  // Name of street x if it tells it from the others.
  function nameApart(x: EdgeId, others: EdgeId[]): string | null {
    const name = graph.map.edges[x].name;
    return name && others.every((y) => graph.map.edges[y].name !== name) ? name : null;
  }

  // Namesakes (Enis Akaygen Sokağı leaves one junction twice to the right) differ in how far they bend.
  function bendApart(x: EdgeId, others: EdgeId[], bend: (e: EdgeId) => number): 'slight' | 'sharp' | null {
    const rest = others.map(bend);
    return bend(x) > Math.max(...rest) ? 'sharp' : bend(x) < Math.min(...rest) ? 'slight' : null;
  }

  function blockerDist(x: EdgeId): number {
    const e = graph.edges[x];
    return hyp(carX - e.blockerX, carZ - e.blockerZ);
  }

  function releaseOutcome() {
    if (!heldOutcome) return;
    events.push({ type: 'decision', ...heldOutcome });
    heldOutcome = null;
  }

  // Past the junction mouth and heading along edge x, away from node n.
  // How the car has left junction n for street x: driven in, or backed in and facing the junction.
  function exitCommitted(n: NodeId, x: EdgeId, car: CarSample): 'driven' | 'backed' | null {
    const nd = graph.nodes[n];
    const { x: ux, z: uz } = exitDir(graph, x, n);
    const depth = (carX - nd.x) * ux + (carZ - nd.z) * uz;
    const [dx, dz] = travelDir(car);
    // Halfway down a very short street is far enough: the next junction is already waiting for its call.
    const far = Math.min(setback(graph, x, n) + graph.map.sidewalk + EXIT_DEPTH, graph.edges[x].length / 2);
    const out = dx * ux + dz * uz;
    return depth < far || Math.abs(out) <= EXIT_DOT ? null : out > 0 ? 'driven' : 'backed';
  }

  function decide(n: NodeId, x: EdgeId, c: Cmd) {
    const { meantEdge, isLie } = c.pub;
    const cost = (e: EdgeId) => c.costs.get(e) ?? Infinity;
    let outcome: DecisionOutcome;
    if (x === meantEdge) {
      if (c.trap) {
        trap = c.trap; // not sprung yet: this counts once the player takes or skips the closed road
        return;
      }
      outcome = isLie ? 'followLie' : 'followTruth';
    }
    // Any way better than the one she lied about sees through it.
    else if (isLie) outcome = cost(x) < cost(meantEdge!) - TIE ? 'dodgeLie' : 'ignoreLie';
    // Another exit as short as the meant one is not ignoring the truth (grids are full of ties), nor is the wrong one of
    // two streets on the called side.
    else outcome = cost(x) <= c.bestCost + TIE || c.sameTurn.includes(x) ? 'followTruth' : 'ignoreTruth';
    if (!isLie && c.sameTurn.includes(x) && cost(x) > c.bestCost + TIE) graph.avoid = { node: n, ein: c.ein, exit: meantEdge! };
    // Taking the only way on says nothing about trust.
    if ([...c.costs.keys()].filter((e) => !discovered.has(e)).length < 2) {
      events.push({ type: 'decision', outcome, node: n, bend: true });
      return;
    }
    if (isLie && opensWith(meantEdge!)) {
      mem.opened = true;
      saveMemory(mem);
    }
    if (outcome === 'ignoreTruth') memory.set(n, 'wrong');
    else if (outcome === 'dodgeLie') memory.set(n, 'right');
    if (outcome !== 'ignoreLie') feel(outcome);
    if (outcome === 'followLie' || outcome === 'dodgeLie') countLie(outcome);
    if (graph.edges[x].fake && !discovered.has(x)) {
      heldOutcome = { outcome, node: n }; // released with the dead-end reveal
      return;
    }
    events.push({ type: 'decision', outcome, node: n });
    if ((c.kind === 'detour' || c.kind === 'spite') && (outcome === 'followLie' || outcome === 'dodgeLie'))
      events.push({ type: 'lieExposed', kind: c.kind, caught: outcome === 'dodgeLie' });
    answer(outcome, c.kind);
  }

  function countLie(outcome: 'followLie' | 'dodgeLie') {
    if (outcome === 'followLie') {
      if (!daily) mem.liesFollowed++;
      shiftLies.followed++;
    } else {
      if (!daily) mem.liesDodged++;
      shiftLies.dodged++;
    }
    saveMemory(mem);
  }

  // What she says to being obeyed or not. kind: of the lie, null for an honest call.
  function answer(outcome: DecisionOutcome, kind: LieKind | null) {
    const m = mood.level();
    const mine = outcome === 'ignoreTruth' || outcome === 'dodgeLie' ? ++answers : 0;
    const back = (id: LineId) => react(id, { ttl: CATCH_FRESH, valid: () => answers === mine });
    if (mods.confessor && (outcome === 'followLie' || outcome === 'dodgeLie') && rnd() < CONFESS_CHANCE) {
      confessIn = CONFESS_AFTER;
      return;
    }
    if (mods.scenic && (outcome === 'followLie' || (outcome === 'followTruth' && rnd() < VIEW_CHANCE))) return react('scenic_view', { ttl: PUNCHLINE_FRESH });
    if (mods.scenic && outcome === 'dodgeLie') return back('scenic_skip');
    if (outcome === 'ignoreTruth') {
      if (m <= moodShown && rnd() < IGNORE_LINE_CHANCE) back(`ign_${m}`); // else mood_up says it
    } else if (outcome === 'dodgeLie') {
      const skipped = kind === 'detour' && rnd() < DETOUR_SKIP_SHARE;
      back(!skipped ? `dodge_${m}` : m <= 1 ? 'detour_skip_calm' : 'detour_skip_angry');
    } else if (outcome === 'followLie') {
      const spite = kind === 'spite' && m >= 2 && rnd() < SPITE_WON_SHARE;
      react(!spite ? `fell_${m}` : m === 3 ? 'spite_won_3' : 'spite_won_2', { ttl: PUNCHLINE_FRESH });
    } else if (outcome === 'followTruth' && rnd() < FOLLOW_LINE_CHANCE && !mods.phoneDead) voice.say(`fol_${m}`, { priority: 'chatter' });
  }

  function onExit(n: NodeId, x: EdgeId) {
    releaseOutcome();
    if (graph.edges[x].fake) {
      enteredFake = { edge: x, followed: !!cmd && cmd.pub.node === n && cmd.pub.meantEdge === x };
      if (!enteredFake.followed && mood.happy() && !discovered.has(x) && blockerDist(x) > FAKE_WARN_DIST) react('fake_warn');
    }
    trap = null;
    droveOn = stretched = fooled = null;
    if (cmd && cmd.pub.node === n) decide(n, x, cmd);
    else if (cmd?.uturn && cmd.pub.isLie) turnDecided('dodgeLie', cmd);
    if (roll?.n === n) roll = null; // the way round may lead back here: the same lie again would never end
    // Round a bend the call stands: the junction it is for is still ahead.
    if (cmd && cmd.bends[0]?.edge === x) {
      cmd.bends.shift();
      upcoming = graph.other(x, n);
      flipTime = bestProg = 0;
      events.push({ type: 'command', command: cmd.pub });
      return;
    }
    issue(graph.other(x, n), x);
  }

  // Backed out of junction n into x: no way chosen yet, the junction is ahead again, now seen from x.
  function onBackedInto(n: NodeId, x: EdgeId) {
    if (x === edge && upcoming === n) return;
    releaseOutcome();
    trap = null;
    droveOn = null;
    issue(n, x);
  }

  function recalc() {
    events.push({ type: 'recalc' });
    recalcShow = RECALC_SHOW;
    recalcs++;
    // Right after a fake-road crash the crash line already covers it.
    if (fakeQuiet > 0) return;
    const m = mood.level();
    if (recalcs < SIGH_AFTER) react(m ? `recalc_${m}` : 're_recalc');
    else if (sighCooldown <= 0) {
      sighCooldown = SIGH_COOLDOWN;
      react(m ? `recalc_${m}` : 're_recalc_sigh');
    }
  }

  function resolveOnEdge(x: EdgeId, car: CarSample) {
    needResolve = false;
    releaseOutcome();
    const e = graph.edges[x];
    const t = towardEnd(x, car) ?? (upcoming !== null && incident(x, upcoming) ? upcoming : e.b);
    issue(t, x);
  }

  function resolveInNode(n: NodeId, car: CarSample) {
    needResolve = false;
    releaseOutcome();
    // The street the car was last on is where it came from; heading lies inside a roundabout or across a square.
    const ein = edge !== null && incident(edge, n) ? edge : entryEdge(n, car);
    carT = graph.edges[ein].b === n ? 1 : 0;
    issue(n, ein);
  }

  // The player drives on instead of turning round, and the junction ahead needs its call now.
  function uturnMissed(x: EdgeId, n: NodeId): boolean {
    if (cmd?.pub.isLie) {
      const close = graph.edges[x].length - progress(x, n) < carSpeed * NAV_LEAD;
      return cmd.spoken ? clock - uturnAt > UTURN_WAIT && (close || (carSpeed > TURN_SLOW && progress(x, n) - uturnFrom > TURN_SEEN)) : close;
    }
    const place = via ?? dest();
    if (!place || plan(graph, { edge: x, t: carT, toward: n }, place).kind !== 'turn') return true;
    const left = graph.edges[x].length - progress(x, n);
    return clock - uturnAt > UTURN_WAIT && left < carSpeed * NAV_LEAD;
  }

  function flipCheck(x: EdgeId, car: CarSample, dt: number) {
    const t = towardEnd(x, car);
    if (upcoming !== null && incident(x, upcoming)) bestProg = Math.max(bestProg, progress(x, upcoming));
    // Obeying "Make a U-turn" is not a recalculation, nor is turning back early on a fake street.
    const wasUturn = cmd?.pub.said === 'uturn' || hidden === x;
    const lostGround = upcoming === null || !incident(x, upcoming) || bestProg - progress(x, upcoming) >= FLIP_BACK;
    if (t === null || t === upcoming || (!wasUturn && !lostGround)) {
      flipTime = 0;
      return;
    }
    flipTime += dt;
    if (flipTime >= FLIP_HOLD) onTurnedRound(t, x);
  }

  function onTurnedRound(t: NodeId, x: EdgeId) {
    const wasUturn = cmd?.pub.said === 'uturn' || hidden === x;
    releaseOutcome();
    droveOn = null;
    if (cmd?.uturn && cmd.pub.isLie) turnDecided('followLie', cmd);
    else if (cmd?.uturn) {
      uturnsIgnored = 0;
      feel('followTruth');
      events.push({ type: 'decision', outcome: 'followTruth', node: -1 });
    }
    issue(t, x);
    if (!wasUturn) recalc();
  }

  // Exit of junction n the car is out along and heading down (not the street it came in on). Both must line up:
  // circling a roundabout lines the heading up with each spoke in turn, but never the position.
  function guessExit(n: NodeId, car: CarSample): EdgeId | null {
    const nd = graph.nodes[n];
    const [dx, dz] = travelDir(car);
    const r = hyp(carX - nd.x, carZ - nd.z) || 1;
    for (const x of nd.edges) {
      if (x === edge) continue;
      const u = exitDir(graph, x, n);
      if (dx * u.x + dz * u.z > GUESS_DOT && ((carX - nd.x) * u.x + (carZ - nd.z) * u.z) / r > GUESS_DOT) return x;
    }
    return null;
  }

  function pinDistance(place: Place): number {
    return Math.max(Math.abs(place.t - carT) * graph.edges[place.edge].length, hyp(carX - place.x, carZ - place.z));
  }

  // Metres to the junction or door behind the bends ahead.
  function bendDistance(c: Cmd, goal: Place): number {
    const turning = passing && passing.exit === c.bends[0].edge;
    const rest = c.bends.slice(turning ? 1 : 0).reduce((m, b) => m + b.length, 0);
    const last = turning && c.bends.length === 1 && c.pub.said === 'arrive';
    const next = last ? goal : graph.nodes[turning ? graph.other(passing!.exit, passing!.node) : upcoming!];
    return hyp(carX - next.x, carZ - next.z) + rest;
  }

  // Metres to where the street is free to turn round in, null when it is free here.
  function turnDistance(c: Cmd): number | null {
    const e = graph.edges[c.ein];
    const d = (c.turnAt - carT * e.length) * (upcoming === e.b ? 1 : -1);
    return d > UTURN_NEAR ? d : null;
  }

  function cmdDistance(): number | null {
    const goal = dest();
    if (!cmd || !goal) return null;
    if (cmd.bends.length && upcoming !== null) return bendDistance(cmd, goal);
    if (passing && cmd.pub.node === passing.node && !graph.edges[passing.exit].fake) {
      if (goal.edge === passing.exit) return pinDistance(goal);
      const next = graph.nodes[graph.other(passing.exit, passing.node)];
      return hyp(carX - next.x, carZ - next.z);
    }
    if (cmd.pub.said === 'uturn') return cmd.uturn ? turnDistance(cmd) : null;
    // Never closer than the pin itself: out on a square beside the street the along-street figure alone undercounts.
    if (cmd.pub.said === 'arrive') return pinDistance(goal);
    if (cmd.pub.node < 0) return null;
    const n = graph.nodes[cmd.pub.node];
    return hyp(carX - n.x, carZ - n.z);
  }

  function fmt1(d: number): string {
    const s = d.toFixed(1);
    return getLang() === 'tr' ? s.replace('.', ',') : s;
  }

  // Not said: a plain "go straight" unless it was rolled aloud (tells, jokes, scripted lines and one that carries the
  // junction memory or an excuse always are, and one that is not obvious), and a line that has worn out.
  const filler = (c: Cmd) => c.mute || ((c.line === 'dir_straight' || c.line.startsWith('md_straight_')) && !c.aloud && !c.unsure && !c.memLine && !c.excuse);

  // An update that makes her call late keeps its own distance.
  const callReach = () => (mods.callDistance < BASE_MODIFIERS.callDistance ? mods.callDistance : Math.max(mods.callDistance, carSpeed * NAV_LEAD));

  // s the car needs for the next d metres.
  const driveTime = (d: number) => Math.max(0, d) / Math.max(carSpeed, TALK_SPEED) + Math.max(0, TALK_SPEED - carSpeed) / (2 * TALK_ACCEL);

  // Must this U-turn be asked for at once? Not out of a dead end, nor back from one for nothing.
  const hurried = (c: Cmd) => c.uturn && fooled !== c.ein;

  // s until her next call has to start: the one to come, or the one at the end of the street the last one led into.
  function roomToTalk(): number {
    if (!cmd || upcoming === null) return Infinity;
    const { said, node, meantEdge: x } = cmd.pub;
    const over = cmd.spoken || filler(cmd);
    if (said === 'uturn') return over ? AFTER_UTURN : hurried(cmd) ? 0 : DEAD_END_HOLD;
    if (said === 'arrive' && over) return Infinity;
    const nd = graph.nodes[upcoming];
    let way = cmdDistance() ?? hyp(carX - nd.x, carZ - nd.z);
    // Already counted to the next junction while the car is leaving this one.
    if (over && passing?.node !== node && x !== null) {
      const goal = dest();
      way += goal?.edge === x ? exitCost(graph, upcoming, x, goal) : graph.edges[x].length;
    }
    return Math.max(driveTime(way) - CALL_LEAD, driveTime(way - callReach()));
  }

  function speakCheck() {
    // A cutscene holds the voice: the call stays unspoken and goes out afterwards if it still applies.
    if (!cmd || cmd.spoken || voice.held?.()) return;
    const d = cmdDistance();
    // The precise tell is called early so its number (an oddly exact one near the real distance) reads odd.
    const precise = cmd.pub.tell === 'precise' && d !== null;
    if (d !== null && d > (cmd.uturn ? UTURN_NEAR + carSpeed * UTURN_REACT : callReach()) && !precise) return;
    const eta = d === null ? Infinity : d / Math.max(carSpeed, ETA_MIN_SPEED);
    // Every second of silence costs street to turn round in.
    const now = cmd.uturn && d === null;
    const due = eta <= NAV_DUE_ETA || now;
    if (fakeQuiet > 0 || (quiet > 0 && eta > CALL_LEAD && !now)) return;
    if (clock - navAt < NAV_GAP && !due) return;
    const left = filler(cmd) || scripted() ? 0 : (voice.left?.() ?? 0);
    if (left > 0 && (d === null ? left < (hurried(cmd) ? UTURN_HOLD : DEAD_END_HOLD) : eta - left > CALL_LATEST)) return;
    cmd.spoken = true;
    if (cmd.uturn && cmd.pub.isLie && upcoming !== null) [uturnAt, uturnFrom] = [clock, progress(cmd.ein, upcoming)];
    // A plain "go straight" is not worth cutting her off, unless it is a lie.
    const drop = left > 0 && cmd.aloud && !cmd.unsure && !cmd.pub.isLie && !cmd.joke && cmd.pub.said === 'straight' && cmd.pub.tell === null;
    // A dead phone says nothing; 'told' still marks the moment for a navigating passenger.
    events.push({ type: 'told', command: cmd.pub });
    if (mods.phoneDead || filler(cmd) || drop || (eta < NAV_LATE_ETA && !scripted())) return;
    navAt = clock;
    if (cmd.joke) jokes.said(cmd.joke, clock);
    const params: Record<string, string | number> = { ...cmd.opts.params };
    if (precise) {
      const said = PRECISE_DIST.reduce((a, b) => (Math.abs(b - d) < Math.abs(a - d) ? b : a));
      cmd.preciseText = distText(said, getLang());
      params.d = said; // voice.ts formats it for the language it is actually spoken in (Beta Voice may flip it)
      preciseHold = PRECISE_HOLD;
    }
    // Worth saying until the junction is passed, the route changes or the order ends: all of them replace cmd.
    const c = cmd;
    const valid = () => cmd === c || cmd?.preSaid === c;
    const then = precise ? null : mergeAhead(c);
    voice.say(cmd.line, { priority: 'nav', params, hesitant: cmd.opts.hesitant, persona: cmd.opts.persona, valid, then: then ?? undefined, ctx: cmd.opts.ctx, take: cmd.joke?.take });
    if (cmd.memLine) voice.say(cmd.memLine, { priority: 'react', valid });
    if (cmd.excuse) voice.say('detour_why', { priority: 'react', valid, ttl: DETOUR_WHY_TTL });
    quiet = QUIET_AFTER_LINE;
    if (cmd.glitch) glitchTime = 0;
  }

  function checkAd(car: CarSample) {
    if (!adAt || hyp(car.x - adAt.x, car.z - adAt.z) > VIA_AD_DIST) return;
    if (!mods.phoneDead) voice.say(script?.viaLine ?? 'ad_sponsor', { priority: 'react', params: { name: tx(adAt.name) } });
    events.push({ type: 'adPassed', name: adAt.name });
    adAt = null;
  }

  function checkFakeHit(car: CarSample) {
    if (struck !== null && blockerDist(struck) > FAKE_HIT_REARM) struck = null;
    if (fakeCooldown > 0 || car.impact < FAKE_HIT_IMPACT) return;
    let hit: EdgeId = -1;
    let bestD = FAKE_HIT_RADIUS;
    for (const e of graph.edges) {
      if (!e.fake) continue;
      const d = hyp(car.x - e.blockerX, car.z - e.blockerZ);
      if (d < bestD) {
        bestD = d;
        hit = e.id;
      }
    }
    if (hit < 0 || hit === struck) return;
    struck = hit;
    fakeCooldown = FAKE_HIT_COOLDOWN;
    const first = !discovered.has(hit);
    const followed = enteredFake?.edge === hit && enteredFake.followed;
    discovered.add(hit);
    if (career) learnRoad(hit);
    events.push({ type: 'fakeRoadHit', edge: hit, first, followed });
    // YOLDAŞ only blames itself when it sent the car in; otherwise it gets smug. Calm, she has an excuse per blocker.
    const m = mood.level();
    const fx = `fx_${graph.edges[hit].blocker ?? 'wall'}`;
    const excuse: LineId = m <= 1 && fx in YOLDAS_LINES ? (fx as LineId) : `crash_mine_${m}`;
    // In a career's first shift always the excuse: it says what that wall was.
    const mine: LineId = !(career && careerShifts() === 0) && rnd() < FELL_AT_BLOCKER ? `fell_${m}` : excuse;
    const own: LineId = angry() ? 'confess_angry' : 'confess_calm';
    let line: LineId = followed ? (!first ? 're_dead_end' : mods.confessor && rnd() < CONFESS_CHANCE ? own : mine) : first ? `crash_own_${m}` : 're_fake_again';
    if (script?.fakeHitLine) {
      line = script.fakeHitLine;
      script = { ...script, fakeHitLine: undefined };
    }
    if (!mods.phoneDead) voice.say(line, { priority: 'react', ttl: PUNCHLINE_FRESH });
    quiet = QUIET_AFTER_FAKE_HIT;
    fakeQuiet = QUIET_AFTER_FAKE_HIT;
  }

  function track(dt: number, car: CarSample) {
    passing = null;
    let pos = graph.locate(car.x, car.z);
    if (pos.kind === 'off' && offTime <= OFF_LOST) pos = wideLocate(car.x, car.z) ?? pos;
    if (pos.kind === 'off') {
      offTime += dt;
      return;
    }
    const lost = offTime > OFF_LOST;
    offTime = 0;

    if (pos.kind === 'node') {
      // Out of one junction straight into the next, too quick for the exit between them to commit.
      const skipped = exitNode !== null && exitNode !== pos.node ? graph.nodes[pos.node].edges.find((x) => incident(x, exitNode!)) : undefined;
      if (skipped !== undefined && target && !needResolve && !lost) {
        carT = graph.edges[skipped].b === pos.node ? 1 : 0;
        onExit(exitNode!, skipped);
        edge = skipped;
      }
      exitNode = pos.node;
      const ex = guessExit(pos.node, car);
      if (ex !== null) passing = { node: pos.node, exit: ex };
      if (target && (needResolve || lost)) {
        const wasResolve = needResolve;
        resolveInNode(pos.node, car);
        if (lost && !wasResolve) recalc();
      } else if (target && edge !== null && incident(edge, pos.node) && upcoming !== pos.node) {
        // Backed out of the street and turned round in the junction: the way on is due here.
        const u = exitDir(graph, edge, pos.node);
        const [dx, dz] = travelDir(car);
        if (dx * u.x + dz * u.z < -EXIT_DOT) onTurnedRound(pos.node, edge);
      }
      return;
    }

    const x = pos.edge;
    carT = pos.t;
    if (!target) {
      // Keep tracking position only; routing starts with the next setTarget.
    } else if (needResolve || lost) {
      const wasResolve = needResolve;
      resolveOnEdge(x, car);
      if (lost && !wasResolve) recalc();
    } else if (exitNode !== null && incident(x, exitNode)) {
      const how = exitCommitted(exitNode, x, car);
      if (!how) {
        passing = { node: exitNode, exit: x };
        return; // still in the junction's mouth: keep the exit pending
      }
      if (how === 'driven') onExit(exitNode, x);
      else onBackedInto(exitNode, x);
    } else if (x !== edge && edge !== null && upcoming !== null && incident(x, upcoming) && incident(edge, upcoming)) {
      onExit(upcoming, x); // corner cut across the sidewalk, never touched the intersection box
    } else if (x !== edge) {
      resolveOnEdge(x, car); // teleport (car placed by the shift)
    } else if (hidden === x && (discovered.has(x) || blockerDist(x) <= REVEAL_DIST)) {
      if (!discovered.has(x)) fakeQuiet = QUIET_BEFORE_FAKE_HIT;
      issue(upcoming as NodeId, x); // now the U-turn
      releaseOutcome();
    } else {
      flipCheck(x, car, dt);
      const goal = dest() ?? target;
      if (cmd?.uturn && upcoming !== null && flipTime <= 0 && uturnMissed(x, upcoming)) {
        if (cmd.pub.isLie) turnDecided('dodgeLie', cmd);
        else {
          uturnsIgnored++;
          droveOn = x;
        }
        issue(upcoming, x);
      } else if (cmd?.pub.said === 'arrive' && x === goal.edge) {
        const towardB = upcoming === graph.edges[x].b;
        const passed = (towardB ? carT - goal.t : goal.t - carT) * graph.edges[x].length;
        if (passed > PASSED_PLACE) issue(upcoming as NodeId, x);
      }
    }
    exitNode = null;
    edge = x;
    // The stretch grew too long halfway down a street, or round a bend that needed no call.
    const place = dest();
    if (dry >= DRY_SPELL && stretched !== x && place && cmd && !cmd.spoken && cmd.pub.node >= 0 && upcoming !== null && flipTime <= 0) stretchLie(cmd.pub.node, cmd.ein, { edge: x, t: carT, toward: upcoming }, place);
  }

  return {
    setTarget(place, kind, ride) {
      target = place;
      targetKind = kind;
      targetRide = ride;
      cmd = null;
      roll = null;
      ahead = null;
      merged = null;
      hidden = null;
      heldOutcome = null;
      trap = null;
      closest = Infinity;
      uturnsIgnored = 0;
      droveOn = stretched = fooled = null;
      graph.avoid = null;
      glitchTime = -1;
      enteredFake = null;
      // A new trap layout makes the found fakes and junction memories meaningless.
      const sig = fakeSignature();
      if (sig !== fakeSig) {
        fakeSig = sig;
        discovered.clear();
        memory.clear();
      }
      if (place && !career && !daily && !scripted()) {
        career = true;
        for (const x of knownRoads()) if (graph.edges[x]?.fake) discovered.add(x);
      }
      if (place && kind === 'pickup') {
        leg = 'pickup';
        startDelivery();
      } else if (place && kind === 'dropoff') startDropoff(place);
      // The first command of a new leg waits for the line that announced it (pickup, order start).
      quiet = QUIET_AFTER_LINE;
      if (kind !== 'dropoff') recalcs = 0;
      needResolve = place !== null;
      if (!place) upcoming = null;
    },
    setModifiers(m) {
      if (m.premium && !mods.premium) {
        premiumT = 0;
        premiumCalls = 0;
      }
      if (m.merge && !mods.merge) liar = rnd() < 0.5 ? 'a' : 'b';
      mods = m;
    },
    setScript(s) {
      script = s;
      if (scripted()) adoptMood();
      via = s?.via ?? null;
      adAt = null;
      firstLinePending = !!s?.firstLine;
      if (cmd && !cmd.spoken && s?.firstLine && firstLineReplaces(cmd.pub.said)) {
        cmd.line = s.firstLine;
        cmd.opts = {};
      }
    },
    save: () => ({ heat: mood.heat(), dry, driven, lieDue, greeted: !xsPending, followed: shiftLies.followed, dodged: shiftLies.dodged }),
    load(k) {
      mood.restore(k.heat);
      ({ dry, driven, lieDue } = k);
      xsPending = !k.greeted;
      shiftLies.followed = k.followed;
      shiftLies.dodged = k.dodged;
      adoptMood();
    },
    setSeed(seed) {
      rnd = seed === null ? rand : seededRandom(seed ^ 0x5eed);
      daily = seed !== null;
      career = false; // the next order says what kind of drive this is
      if (!daily) return;
      mood.startShift(0); // she holds no grudge from the player's own shifts: a temper changes what she lies about
      adoptMood();
    },
    relocate() {
      offTime = 0;
      flipTime = 0;
      if (!target) return;
      needResolve = true;
      recalc();
    },
    upset() {
      if (mood.level() < 2) getAngry();
    },
    reset() {
      discovered.clear();
      memory.clear();
      fakeSig = fakeSignature();
      mood.startShift(mem.lastEndLevel);
      xsPending = true;
      shiftLies.followed = 0;
      shiftLies.dodged = 0;
      leg = 'none';
      door = null;
      insiderRolled = false;
      carry = [];
      enteredFake = null;
      via = null;
      adAt = null;
      premiumT = 0;
      premiumCalls = 0;
      lieDue = true;
      dry = driven = 0;
      jokes.reset();
      confessIn = -1;
      batteryIn = BATTERY_FIRST;
      persona = 'a';
      script = null;
      adoptMood();
      firstLinePending = false;
      target = null;
      targetKind = null;
      cmd = null;
      roll = null;
      ahead = null;
      merged = null;
      hidden = null;
      heldOutcome = null;
      trap = null;
      upcoming = null;
      needResolve = false;
      recalcs = 0;
      recalcShow = 0;
      glitchTime = -1;
      quiet = 0;
      fakeQuiet = 0;
      fakeCooldown = 0;
      struck = null;
      droveOn = stretched = fooled = null;
      graph.avoid = null;
      offTime = 0;
      flipTime = 0;
    },
    update(dt, car) {
      events = carry;
      carry = [];
      clock += Math.min(dt, MAX_CLOCK_STEP);
      quiet -= dt;
      fakeQuiet -= dt;
      fakeCooldown -= dt;
      recalcShow -= dt;
      preciseHold -= dt;
      sighCooldown -= dt;
      mood.tick(dt);
      if (target && mods.premium) {
        const was = premiumPerfect();
        premiumT += dt;
        if (was && !premiumPerfect()) react('re_premium_over');
      }
      if (!target) confessIn = -1; // the job is over, so is the moment
      if (confessIn >= 0 && (confessIn -= dt) < 0) react(angry() ? 'confess_angry' : 'confess_calm', { ttl: PUNCHLINE_FRESH });
      if (target && mods.battery && !scripted() && !voice.held?.() && (batteryIn -= dt) < 0) {
        batteryIn = BATTERY_EVERY[0] + rnd() * (BATTERY_EVERY[1] - BATTERY_EVERY[0]);
        react('battery_low');
      }
      if (glitchTime >= 0) glitchTime += dt;
      if (target && car.speed > DIR_MIN_SPEED && !voice.held?.()) {
        dry += dt;
        driven += dt;
      }
      carX = car.x;
      carZ = car.z;
      carHeading = car.heading;
      carSpeed = car.speed;

      checkFakeHit(car);
      checkAd(car);
      if (door?.decoy && hyp(car.x - door.decoy.x, car.z - door.decoy.z) < DOOR_REACH) {
        door.decoy = null;
        ahead = null;
        merged = null;
        events.push({ type: 'wrongDoor' }, { type: 'lieExposed', kind: 'door', caught: false });
        react('door_wrong', { ttl: PUNCHLINE_FRESH });
        needResolve = true;
      }

      if (voice.held?.()) {
        merged = null;
        if (cmd?.preSaid) {
          cmd.preSaid = null;
          cmd.spoken = false;
        }
      }
      if (xsPending && target && targetKind === 'pickup' && !scripted() && !voice.held?.()) greet();
      track(dt, car);
      if (target) speakCheck();
      const d = target ? cmdDistance() : null;
      voice.turnAhead(d === null ? null : d / Math.max(car.speed, ETA_MIN_SPEED), target && !scripted() ? roomToTalk() : Infinity);
      syncMood();
      return events;
    },
    view() {
      const base = {
        mood: mood.level(),
        dest: target ? { x: target.x, z: target.z } : null,
        car: { x: carX, z: carZ, heading: carHeading },
      };
      if (!target) return { ...NO_VIEW, ...base };
      if (mods.phoneDead) return { ...NO_VIEW, ...base, target: targetKind };
      const recalcing = offTime > OFF_LOST || recalcShow > 0;
      const c = cmd;
      let icon: NavView['icon'] = 'none';
      if (recalcing) icon = 'recalc';
      else if (c?.locked) icon = 'none';
      else if (c) icon = c.pub.said === 'arrive' ? (c.pub.arriveSide === 'left' ? 'arrive_left' : 'arrive_right') : c.pub.said;
      // New target while off the streets: no call can be made until the car is back on one. 'none' here left the
      // phone's arrow box blank (no arrow, no distance) for up to OFF_LOST; it is the route being worked out.
      else if (offTime > 0) icon = 'recalc';
      // Silent Mode: a junction arrow only shows up close to the junction.
      if (mods.silent && c && c.pub.node >= 0 && icon !== 'recalc') {
        const d = cmdDistance();
        if (d !== null && d > SILENT_ARROW_DIST) icon = 'none';
      }
      const distance = recalcing || mods.hideDistance ? null : cmdDistance();
      let distanceText: string | null = null;
      if (distance !== null && c?.pub.tell === 'precise') {
        distanceText = `${c.preciseText !== null && preciseHold > 0 ? c.preciseText : fmt1(distance)} m`;
      } else if (distance !== null) distanceText = `${Math.round(distance / 5) * 5} m`;
      const glitch =
        glitchTime >= 0 && glitchTime % GLITCH_PERIOD < GLITCH_LEN && Math.floor(glitchTime / GLITCH_FLICKER) % 3 !== 2;
      const junction = icon === 'left' || icon === 'right' || icon === 'straight' ? c : null;
      return { icon, distance, distanceText, glitch, fork: junction?.fork, street: junction?.street, bend: junction?.bend, earnest: icon === 'uturn' && !!c?.uturn && !c.pub.isLie && fooled === c.ein, target: targetKind, locked: c?.locked ?? false, trial: premiumPerfect() ? PREMIUM_FREE - premiumT : undefined, ...base };
    },
    mapInfo() {
      // Painted walls last: a card that shows some of the closed roads must not spoil the best of them.
      const hidden = graph.edges.filter((e) => e.fake && !discovered.has(e.id)).sort((a, b) => Number(a.blocker === 'mural') - Number(b.blocker === 'mural'));
      return { discovered: [...discovered], revealed: hidden.slice(0, mods.revealFakes).map((e) => e.id) };
    },
    // Safe after setTarget(null): mood still applies, and a cancel never says door_caught.
    orderResult(r) {
      if (door?.decoy && r !== 'cancelled') {
        react('door_caught');
        carry.push({ type: 'lieExposed', kind: 'door', caught: true });
      }
      door = null;
      leg = 'none';
      if (r === 'onTime') feel('onTime');
      else if (r === 'cancelled') feel('cancelled');
    },
    endShift(reason) {
      if (daily) return; // the career goes on as if it had not been
      mem.shifts++;
      mem.lastEnd = reason;
      mem.lastEndLevel = mood.real();
      mem.lastShiftFollowed = shiftLies.followed;
      mem.lastShiftDodged = shiftLies.dodged;
      saveMemory(mem);
    },
  };
}
