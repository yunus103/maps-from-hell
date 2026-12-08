import type {
  BlockerKind,
  CarSample,
  DecisionOutcome,
  EdgeId,
  LineId,
  NavCommand,
  NavEvent,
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
  TellKind,
  Turn,
  Voice,
} from './types';
import { BASE_MODIFIERS } from './types';
import { getLang, tx } from './lang';
import { CONF_PERCENT, PRECISE_DIST, distText } from './lines';
import { seededRandom } from './shift';
import { exitDir, setback, type WorldGraph } from '../world/roadGraph';
import { hyp } from '../hyp';

// A lie is always a fake street not yet found this layout: those are the visible gags, and following one costs a
// dead end and a reverse. Where no such exit exists YOLDAŞ may instead pick a "safe" detour: an honest but slower
// real route, so trusting it buys multiplier at the price of time.
const LIE_FAKE_MUL = 1.6;
const DETOUR_CHANCE = 0.1; // + DETOUR_STRESS × stress
const DETOUR_STRESS = 0.15;
// Tells are a noisy bet: honest lines hesitate too, more when YOLDAŞ is stressed and as the shift goes on.
const FALSE_TELL_BASE = 0.12;
const FALSE_TELL_LEVEL = 0.012;
const FALSE_TELL_STRESS = 0.08;
const FALSE_TELL_MAX = 0.25;
// Stress (0..1): rises with recalculations, crashes into fakes and ignored instructions; decays over time.
const STRESS_RECALC = 0.2;
const STRESS_FAKE = 0.3;
const STRESS_IGNORED = 0.15;
const STRESS_DECAY = 0.03; // per s
// Crowdsourced Routes: share of junctions answered by a user comment, and how often the comment is wrong.
const CROWD_SHARE = 0.4;
const CROWD_WRONG = 0.4;
// Merge Update: the lying persona lies this often where it can.
const MERGE_LIE = 0.5;
// Premium Trial: perfect for this long (driving time with a target), then every n-th junction call is locked.
const PREMIUM_FREE = 60;
const PREMIUM_LOCK_EVERY = 3;
// Silent Mode: the arrow only shows this close to the junction.
const SILENT_ARROW_DIST = 25;
// Confidence Meter (values from CONF_PERCENT): honest calls claim CONF_TRUE_MIN..99 %, lies often a cocky
// CONF_COCKY+, otherwise anything below CONF_LIE_MAX.
const CONF_TRUE_MIN = 55;
const CONF_LIE_COCKY = 0.4;
const CONF_COCKY = 97;
const CONF_LIE_MAX = 90;
// Memory: "last time you didn't trust me here".
const MEMORY_LINE_CHANCE = 0.7;
const DETOUR_SKIP_LINE_CHANCE = 0.5;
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
const RHYMES = ['', '_2', '_3'] as const; // Rhyme Engine variants per direction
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
const IGNORE_LINE_CHANCE = 0.4;
const DODGE_LINE_CHANCE = 0.3;
const SIGH_AFTER = 3;
// The next command waits for YOLDAŞ's previous line to finish, unless the intersection is already close.
const QUIET_AFTER_LINE = 2;
const QUIET_AFTER_FAKE_HIT = 2.5;
const URGENT_DIST = 15;
// Grid streets give many equal-length routes: exits within this of the best cost are equally good (never a "lie").
const TIE = 1;
const PASSED_PLACE = 6; // m past the destination before "arrive" becomes "U-turn"
const ETA_MIN_SPEED = 2; // m/s: a crawling car still counts as approaching the junction (voice chatter hold)

const lieChance = (level: number) => Math.min(0.35, 0.15 + 0.03 * level);
const tellChance = (level: number) => Math.max(0.55, 0.8 - 0.04 * level);

interface Cmd {
  pub: NavCommand;
  costs: Map<EdgeId, number>;
  bestCost: number;
  line: LineId;
  opts: SayOptions;
  spoken: boolean;
  glitch: boolean;
  preciseText: string | null; // precise tell: the distance as spoken, shown on the phone for PRECISE_HOLD
  locked: boolean; // Premium Trial: no direction shown
  memLine: LineId | null; // said right after the command
}

const NO_VIEW: NavView = { icon: 'none', distance: null, distanceText: null, glitch: false, target: null };

// Fake-road hit lines per blocker kind; kinds without their own lines use the generic ones.
const KIND_LINES: Partial<Record<BlockerKind, { mine: LineId; own: LineId }>> = {
  mural: { mine: 'fk_mural_mine', own: 'fk_mural_own' },
  quay: { mine: 'fk_quay_mine', own: 'fk_quay_own' },
  mosque: { mine: 'fk_mosque_mine', own: 'fk_mosque_own' },
  teagarden: { mine: 'fk_teagarden_mine', own: 'fk_teagarden_own' },
  market: { mine: 'fk_market_mine', own: 'fk_market_own' },
  pit: { mine: 'fk_pit_mine', own: 'fk_pit_own' },
  parking: { mine: 'fk_parking_mine', own: 'fk_parking_own' },
};

export function createNavigator(graph: WorldGraph, voice: Voice, rand: () => number = Math.random): Navigator {
  let rnd = rand; // Daily Route swaps in a seeded stream
  let mods: ShiftModifiers = BASE_MODIFIERS;
  let level = 0;
  let script: NavScript | null = null;
  let firstLinePending = false;
  let target: Place | null = null;
  let targetKind: TargetKind | null = null;
  const discovered = new Set<EdgeId>();
  let fakeSig = ''; // fake edge ids of the layout `discovered` belongs to
  let via: Place | null = null; // Sponsored Route waypoint still ahead
  let adAt: Place | null = null; // sponsor whose ad plays when the car is close
  let stress = 0;
  let enteredFake: { edge: EdgeId; followed: boolean } | null = null;
  const memory = new Map<NodeId, 'right' | 'wrong'>(); // last distrust at a junction: right = dodged a lie
  let premiumT = 0;
  let premiumCalls = 0;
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
  let heldOutcome: { outcome: DecisionOutcome; node: NodeId; detour: boolean } | null = null;
  let events: NavEvent[] = [];
  // Lie roll of the current node visit: recalcs and re-resolves reuse it instead of rolling again.
  let roll: { n: NodeId; ein: EdgeId; meant: EdgeId; tell: TellKind | null; crowd: boolean; detour: boolean; persona: Persona } | null = null;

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

  function travelDir(car: CarSample): [number, number] {
    const v = hyp(car.vx, car.vz);
    return v > DIR_MIN_SPEED ? [car.vx / v, car.vz / v] : [Math.sin(car.heading), Math.cos(car.heading)];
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

  function exitCost(n: NodeId, x: EdgeId, place: Place): number {
    const e = graph.edges[x];
    if (e.fake) return Infinity;
    // distToPlace from the far node would route back along this edge; measure from n directly instead.
    if (place.edge === x) return (n === e.a ? place.t : 1 - place.t) * e.length;
    return e.length + graph.distToPlace(graph.other(x, n), place);
  }

  function react(id: LineId) {
    if (mods.phoneDead) return;
    voice.say(id, { priority: 'react' });
    quiet = QUIET_AFTER_LINE;
  }

  // FTUE scripts keep the session deterministic; a sponsor waypoint alone does not.
  const scripted = () => script !== null && !script.via;
  const addStress = (d: number) => (stress = Math.min(1, stress + d));
  const premiumPerfect = () => mods.premium && premiumT < PREMIUM_FREE;

  function fakeSignature(): string {
    return graph.edges.filter((e) => e.fake).map((e) => e.id).join(',');
  }

  function pickTell(said: Turn): TellKind {
    if (said === 'uturn') return 'glitch';
    const r = rnd();
    // Early on the loudest tell (hesitation) dominates so players learn it first.
    if (level < 3) return r < 0.5 ? 'hesitate' : r < 0.7 ? 'suggest' : r < 0.85 ? 'precise' : 'glitch';
    return r < 0.25 ? 'hesitate' : r < 0.5 ? 'suggest' : r < 0.75 ? 'precise' : 'glitch';
  }

  function lineFor(said: Turn, tell: TellKind | null, opts: SayOptions, crowd: boolean): LineId {
    if (said === 'uturn') return 'dir_uturn';
    if (tell === 'hesitate') {
      opts.hesitant = true;
      return `hes_${said}`;
    }
    if (tell === 'suggest') return `sug_${said}`;
    if (tell === 'precise') return `pre_${said}`;
    if (crowd) return `crowd_${said}`;
    if (mods.merge && opts.persona === 'b') return `mrg_${said}`;
    if (mods.rude) return `rude_${said}`;
    if (mods.teyzeVoice) return `tz_${said}`;
    if (mods.oldMap) return `old_${said}`;
    if (mods.confidence) return `conf_${said}`;
    return mods.rhyme ? `rhyme_${said}${RHYMES[Math.floor(rnd() * RHYMES.length)]}` : `dir_${said}`;
  }

  // Confidence Meter: a number that leans true but lies too.
  function confidence(isLie: boolean): number {
    const cocky = isLie && rnd() < CONF_LIE_COCKY;
    const pool = CONF_PERCENT.filter((p) => (!isLie ? p >= CONF_TRUE_MIN && p < 100 : cocky ? p >= CONF_COCKY : p < CONF_LIE_MAX));
    return pool[Math.floor(rnd() * pool.length)];
  }

  function setCmd(pub: NavCommand, costs: Map<EdgeId, number>, bestCost: number, line: LineId, opts: SayOptions) {
    if (firstLinePending && script?.firstLine) {
      line = script.firstLine;
      opts = {};
    }
    firstLinePending = false;
    cmd = { pub, costs, bestCost, line, opts, spoken: false, glitch: pub.tell === 'glitch', preciseText: null, locked: false, memLine: null };
    glitchTime = -1;
    events.push({ type: 'command', command: pub });
  }

  // Command for node n, approached along edge ein.
  function issue(n: NodeId, ein: EdgeId) {
    upcoming = n;
    flipTime = 0;
    bestProg = incident(ein, n) ? progress(ein, n) : 0;
    hidden = null;
    if (via && via.edge === ein) {
      // On the sponsor's street: the ad plays on the way past, routing goes on to the real target.
      adAt = via;
      via = null;
    }
    const place = via ?? target;
    if (!place) return;
    const e = graph.edges[ein];

    if (place.edge === ein) {
      const towardB = n === e.b;
      const ahead = towardB ? place.t > carT : place.t < carT;
      const pub: NavCommand = { node: -1, said: 'uturn', meantEdge: ein, isLie: false, tell: null, arriveSide: null };
      if (!ahead) return setCmd(pub, new Map(), 0, 'dir_uturn', {});
      const left = ((place.side === 1) === towardB) !== mods.swapLeftRight;
      pub.said = 'arrive';
      pub.arriveSide = left ? 'left' : 'right';
      return setCmd(pub, new Map(), 0, left ? 'dir_arrive_left' : 'dir_arrive_right', {});
    }

    // On a fake street heading for the blocker: the far node is unreachable, the only way on is back.
    if (e.fake && (n === e.b ? carT < 0.5 : carT > 0.5)) {
      const pub: NavCommand = { node: -1, said: 'uturn', meantEdge: ein, isLie: false, tell: null, arriveSide: null };
      if (!discovered.has(ein) && blockerDist(ein) > REVEAL_DIST) {
        // Silent "straight" (the lie was already spoken); node -1 so it never produces a decision.
        hidden = ein;
        setCmd({ ...pub, said: 'straight' }, new Map(), 0, 'dir_straight', {});
        if (cmd) cmd.spoken = true;
        return;
      }
      return setCmd(pub, new Map(), 0, 'dir_uturn', {});
    }

    let exits = graph.nodes[n].edges.filter((x) => x !== ein);
    if (!exits.length) exits = [ein];
    const costs = new Map<EdgeId, number>();
    let best = exits[0];
    let bestCost = Infinity;
    for (const x of exits) {
      const c = exitCost(n, x, place);
      costs.set(x, c);
      if (c < bestCost) {
        bestCost = c;
        best = x;
      }
    }
    if (bestCost === Infinity) {
      // Only fake exits ahead (a dead end): never point into a blocker.
      const pub: NavCommand = { node: -1, said: 'uturn', meantEdge: ein, isLie: false, tell: null, arriveSide: null };
      return setCmd(pub, new Map(), 0, 'dir_uturn', {});
    }
    const from = graph.other(ein, n);
    const turnTo = (x: EdgeId) => graph.turn(from, n, graph.other(x, n));

    let meant = best;
    let line: LineId | null = null;
    let tell: TellKind | null = null;
    let isScripted = false;
    let forcedLines: { left: LineId; right: LineId } | null = null;
    const forced = script?.forced;
    const opts: SayOptions = {};
    const rolled = !scripted() && roll !== null && roll.n === n && roll.ein === ein && exits.includes(roll.meant);
    let crowd = false;
    let detour = false;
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
      detour = roll.detour;
    } else if (!scripted()) {
      // Scripted sessions (FTUE) stay deterministic: no random lies or tells.
      const fresh = exits.filter((x) => graph.edges[x].fake && !discovered.has(x));
      const detours = exits.filter((x) => !graph.edges[x].fake && (costs.get(x) ?? Infinity) > bestCost + TIE && turnTo(x) !== 'uturn');
      const honestNow = mods.honest || mods.phoneDead || premiumPerfect() || (mods.merge && persona !== liar);
      if (!honestNow && mods.crowd && rnd() < CROWD_SHARE) {
        crowd = true;
        const wrong = [...fresh, ...detours];
        if (wrong.length && rnd() < CROWD_WRONG) meant = wrong[Math.floor(rnd() * wrong.length)];
      } else if (!honestNow) {
        const p = mods.merge ? MERGE_LIE : lieChance(level) * mods.lieChanceMul * LIE_FAKE_MUL;
        if (fresh.length && rnd() < p) meant = fresh[Math.floor(rnd() * fresh.length)];
        else if (detours.length && !mods.merge && rnd() < DETOUR_CHANCE + DETOUR_STRESS * stress) {
          meant = detours[Math.floor(rnd() * detours.length)];
          detour = true;
        }
      }
    }

    const isLie = !detour && (costs.get(meant) ?? Infinity) > bestCost + TIE;
    let said = turnTo(meant);
    if (mods.swapLeftRight) said = said === 'left' ? 'right' : said === 'right' ? 'left' : said;
    // The scripted line names the direction, so it must be the one the arrow shows; otherwise the generic hesitant call.
    if (forcedLines && (said === 'left' || said === 'right')) line = forcedLines[said];

    // No tells on user comments, on the merged personas (the voice is the tell) or while honesty is guaranteed.
    const tellsOff = crowd || mods.merge || mods.honest || premiumPerfect() || mods.phoneDead;
    if (!line && !scripted() && !rolled && !tellsOff) {
      const falseTell = Math.min(FALSE_TELL_MAX, FALSE_TELL_BASE + FALSE_TELL_LEVEL * level + FALSE_TELL_STRESS * stress);
      if (rnd() < (isLie ? tellChance(level) * mods.tellChanceMul : falseTell)) tell = pickTell(said);
    }
    if (!scripted()) roll = { n, ein, meant, tell, crowd, detour, persona };
    if (!line) line = lineFor(said, tell, opts, crowd);
    const locked = !scripted() && mods.premium && !premiumPerfect() && ++premiumCalls % PREMIUM_LOCK_EVERY === 0;
    // A locked call designates nothing: node -1 keeps it out of the decisions.
    const pub: NavCommand = { node: locked ? -1 : n, said, meantEdge: meant, isLie: !locked && isLie, tell: locked ? null : tell, arriveSide: null, detour };
    setCmd(pub, costs, bestCost, locked ? 'prem_locked' : line, locked ? {} : opts);
    if (!cmd) return;
    cmd.locked = locked;
    if (isScripted) cmd.glitch = true;
    if (mods.confidence && !locked) cmd.opts.params = { p: confidence(isLie) };
    const mem = memory.get(n);
    if (mem && !scripted() && !locked && rnd() < MEMORY_LINE_CHANCE) {
      cmd.memLine = mem === 'right' ? 're_mem_right' : 're_mem_wrong';
      memory.delete(n);
    }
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
  function exitCommitted(n: NodeId, x: EdgeId, car: CarSample): boolean {
    const nd = graph.nodes[n];
    const { x: ux, z: uz } = exitDir(graph, x, n);
    const depth = (carX - nd.x) * ux + (carZ - nd.z) * uz;
    const [dx, dz] = travelDir(car);
    return depth >= setback(graph, x, n) + graph.map.sidewalk + EXIT_DEPTH && dx * ux + dz * uz > EXIT_DOT;
  }

  function decide(n: NodeId, x: EdgeId, c: Cmd) {
    let outcome: DecisionOutcome;
    const short = (c.costs.get(x) ?? Infinity) <= c.bestCost + TIE;
    const detour = c.pub.detour === true;
    if (x === c.pub.meantEdge) outcome = c.pub.isLie ? 'followLie' : 'followTruth';
    // Skipping a safe detour for a road at least as short as it is distrust, not a mistake: shift softens it.
    else if (detour) outcome = 'ignoreTruth';
    // Another exit as short as the meant one is not ignoring the truth (grids are full of ties).
    else if (!c.pub.isLie) outcome = short ? 'followTruth' : 'ignoreTruth';
    else outcome = short ? 'dodgeLie' : 'ignoreLie';
    if (outcome === 'ignoreTruth' && !detour) {
      memory.set(n, 'wrong');
      addStress(STRESS_IGNORED);
    } else if (outcome === 'dodgeLie') memory.set(n, 'right');
    if (graph.edges[x].fake && !discovered.has(x)) {
      heldOutcome = { outcome, node: n, detour }; // released with the dead-end reveal
      return;
    }
    events.push({ type: 'decision', outcome, node: n, detour });
    if (detour && outcome === 'ignoreTruth') {
      if (rnd() < DETOUR_SKIP_LINE_CHANCE) react('re_detour_skip');
    } else if (outcome === 'ignoreTruth' && rnd() < IGNORE_LINE_CHANCE) react(rnd() < 0.5 ? 're_ignore_1' : 're_ignore_2');
    else if (outcome === 'dodgeLie' && rnd() < DODGE_LINE_CHANCE) react('re_dodged');
  }

  function onExit(n: NodeId, x: EdgeId) {
    releaseOutcome();
    if (graph.edges[x].fake) {
      enteredFake = { edge: x, followed: !!cmd && cmd.pub.node === n && cmd.pub.meantEdge === x };
    }
    if (cmd && cmd.pub.node === n) decide(n, x, cmd);
    issue(graph.other(x, n), x);
  }

  function recalc() {
    events.push({ type: 'recalc' });
    recalcShow = RECALC_SHOW;
    recalcs++;
    addStress(STRESS_RECALC);
    // Right after a fake-road crash the crash line already covers it.
    if (fakeQuiet > 0) return;
    if (recalcs < SIGH_AFTER) react('re_recalc');
    else if (sighCooldown <= 0) {
      sighCooldown = SIGH_COOLDOWN;
      react('re_recalc_sigh');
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
    if (flipTime < FLIP_HOLD) return;
    releaseOutcome();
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

  function cmdDistance(): number | null {
    if (!cmd || !target) return null;
    if (passing && cmd.pub.node === passing.node && !graph.edges[passing.exit].fake) {
      if (target.edge === passing.exit) return pinDistance(target);
      const next = graph.nodes[graph.other(passing.exit, passing.node)];
      return hyp(carX - next.x, carZ - next.z);
    }
    if (cmd.pub.said === 'uturn') return null;
    // Never closer than the pin itself: out on a square beside the street the along-street figure alone undercounts.
    if (cmd.pub.said === 'arrive') return pinDistance(target);
    if (cmd.pub.node < 0) return null;
    const n = graph.nodes[cmd.pub.node];
    return hyp(carX - n.x, carZ - n.z);
  }

  function fmt1(d: number): string {
    const s = d.toFixed(1);
    return getLang() === 'tr' ? s.replace('.', ',') : s;
  }

  function speakCheck() {
    if (!cmd || cmd.spoken) return;
    const d = cmdDistance();
    // The precise tell is called early so its number (an oddly exact one near the real distance) reads odd.
    const precise = cmd.pub.tell === 'precise' && d !== null;
    if (d !== null && d > mods.callDistance && !precise) return;
    if (fakeQuiet > 0 || (quiet > 0 && (d === null || d > URGENT_DIST))) return;
    cmd.spoken = true;
    // A dead phone says nothing; 'told' still marks the moment for a navigating passenger.
    events.push({ type: 'told', command: cmd.pub });
    if (mods.phoneDead) return;
    const params: Record<string, string | number> = { ...cmd.opts.params };
    if (precise) {
      const said = PRECISE_DIST.reduce((a, b) => (Math.abs(b - d) < Math.abs(a - d) ? b : a));
      cmd.preciseText = distText(said, getLang());
      params.d = said; // voice.ts formats it for the language it is actually spoken in (Beta Voice may flip it)
      preciseHold = PRECISE_HOLD;
    }
    // Worth saying until the junction is passed, the route changes or the order ends: all of them replace cmd.
    const c = cmd;
    const valid = () => cmd === c;
    voice.say(cmd.line, { priority: 'nav', params, hesitant: cmd.opts.hesitant, persona: cmd.opts.persona, valid });
    if (cmd.memLine) voice.say(cmd.memLine, { priority: 'react', valid });
    quiet = QUIET_AFTER_LINE;
    if (cmd.glitch) glitchTime = 0;
  }

  function checkAd(car: CarSample) {
    if (!adAt || hyp(car.x - adAt.x, car.z - adAt.z) > VIA_AD_DIST) return;
    if (!mods.phoneDead) voice.say(script?.viaLine ?? 'ad_sponsor', { priority: 'react', params: { name: tx(adAt.name) } });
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
    addStress(STRESS_FAKE);
    events.push({ type: 'fakeRoadHit', edge: hit, first, followed });
    // YOLDAŞ only blames itself when it sent the car in; otherwise it gets smug.
    const kind = KIND_LINES[graph.edges[hit].blocker ?? 'wall'];
    let line: LineId = followed
      ? first ? (kind?.mine ?? 're_crash_mine') : 're_dead_end'
      : first ? (kind?.own ?? 're_fake_own') : 're_fake_again';
    if (script?.fakeHitLine) {
      line = script.fakeHitLine;
      script = { ...script, fakeHitLine: undefined };
    }
    if (!mods.phoneDead) voice.say(line, { priority: 'react' });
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
      exitNode = pos.node;
      const ex = guessExit(pos.node, car);
      if (ex !== null) passing = { node: pos.node, exit: ex };
      if (target && (needResolve || lost)) {
        const wasResolve = needResolve;
        resolveInNode(pos.node, car);
        if (lost && !wasResolve) recalc();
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
      if (!exitCommitted(exitNode, x, car)) {
        passing = { node: exitNode, exit: x };
        return; // still in the junction's mouth: keep the exit pending
      }
      onExit(exitNode, x);
    } else if (x !== edge && edge !== null && upcoming !== null && incident(x, upcoming) && incident(edge, upcoming)) {
      onExit(upcoming, x); // corner cut across the sidewalk, never touched the intersection box
    } else if (x !== edge) {
      resolveOnEdge(x, car); // teleport (car placed by the shift)
    } else if (hidden === x && (discovered.has(x) || blockerDist(x) <= REVEAL_DIST)) {
      issue(upcoming as NodeId, x); // now the U-turn
      releaseOutcome();
    } else {
      flipCheck(x, car, dt);
      if (cmd?.pub.said === 'arrive' && x === target.edge) {
        const towardB = upcoming === graph.edges[x].b;
        const passed = (towardB ? carT - target.t : target.t - carT) * graph.edges[x].length;
        if (passed > PASSED_PLACE) issue(upcoming as NodeId, x);
      }
    }
    exitNode = null;
    edge = x;
  }

  return {
    setTarget(place, kind) {
      target = place;
      targetKind = kind;
      cmd = null;
      roll = null;
      hidden = null;
      heldOutcome = null;
      glitchTime = -1;
      enteredFake = null;
      // A new trap layout makes the found fakes and junction memories meaningless.
      const sig = fakeSignature();
      if (sig !== fakeSig) {
        fakeSig = sig;
        discovered.clear();
        memory.clear();
      }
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
    setDifficulty(l) {
      level = l;
    },
    setScript(s) {
      script = s;
      via = s?.via ?? null;
      adAt = null;
      firstLinePending = !!s?.firstLine;
      if (cmd && !cmd.spoken && s?.firstLine) {
        cmd.line = s.firstLine;
        cmd.opts = {};
        firstLinePending = false;
      }
    },
    setSeed(seed) {
      rnd = seed === null ? rand : seededRandom(seed ^ 0x5eed);
    },
    relocate() {
      offTime = 0;
      flipTime = 0;
      if (!target) return;
      needResolve = true;
      recalc();
    },
    reset() {
      discovered.clear();
      memory.clear();
      fakeSig = fakeSignature();
      stress = 0;
      enteredFake = null;
      via = null;
      adAt = null;
      premiumT = 0;
      premiumCalls = 0;
      persona = 'a';
      script = null;
      firstLinePending = false;
      target = null;
      targetKind = null;
      cmd = null;
      roll = null;
      hidden = null;
      heldOutcome = null;
      upcoming = null;
      needResolve = false;
      recalcs = 0;
      recalcShow = 0;
      glitchTime = -1;
      quiet = 0;
      fakeQuiet = 0;
      fakeCooldown = 0;
      struck = null;
      offTime = 0;
      flipTime = 0;
    },
    update(dt, car) {
      events = [];
      quiet -= dt;
      fakeQuiet -= dt;
      fakeCooldown -= dt;
      recalcShow -= dt;
      preciseHold -= dt;
      sighCooldown -= dt;
      stress = Math.max(0, stress - STRESS_DECAY * dt);
      if (target && mods.premium) {
        const was = premiumPerfect();
        premiumT += dt;
        if (was && !premiumPerfect()) react('re_premium_over');
      }
      if (glitchTime >= 0) glitchTime += dt;
      carX = car.x;
      carZ = car.z;

      checkFakeHit(car);
      checkAd(car);

      track(dt, car);
      if (target) speakCheck();
      const d = target ? cmdDistance() : null;
      voice.turnAhead(d === null ? null : d / Math.max(car.speed, ETA_MIN_SPEED));
      return events;
    },
    view() {
      if (!target) return NO_VIEW;
      if (mods.phoneDead) return { ...NO_VIEW, target: targetKind };
      const recalcing = offTime > OFF_LOST || recalcShow > 0;
      const c = cmd;
      let icon: NavView['icon'] = 'none';
      if (recalcing) icon = 'recalc';
      else if (c?.locked) icon = 'none';
      else if (c) icon = c.pub.said === 'arrive' ? (c.pub.arriveSide === 'left' ? 'arrive_left' : 'arrive_right') : c.pub.said;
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
      return { icon, distance, distanceText, glitch, target: targetKind, locked: c?.locked ?? false };
    },
  };
}
