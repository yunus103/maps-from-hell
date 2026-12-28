// Drive QA "follow YOLDAŞ" mode: plays a real shift like a player. Menus by keys (Enter, 1–3), driving by a fake
// gamepad (the same input path a pad uses), turns chosen from the navigator's icon (graph.turn at the next junction),
// lies obeyed: into a fake street, up to the blocker, U-turn out, let it reroute. The game's own frame loop runs
// everything (physics, nav, shift); this module only reads state and sets the pad, so nothing is stepped twice.
// Open http://localhost:5176/tools/map/driveQA.html?dev&map=besiktas (rAF on a timer: the hidden pane fires none),
// start node tools/map/driveQA.sink.mjs, then: const f = await import('/tools/map/driveQA.follow.ts'); f.start(5)
// f.status() · f.nextShot() (resolves with a wanted screenshot name; take it, then f.ack()) · f.save()
import * as THREE from 'three';
import RAPIER from '@dimforge/rapier3d-compat';
import { buildPath, angDiff, type Path, type Trav } from './driveQA';
import type { NavEvent, RoadEdge, ShiftEvent, Turn } from '../../src/game/types';

/* eslint-disable @typescript-eslint/no-explicit-any */
const M = (window as any).__mfh;
const game = M.game;
const graph = M.graph;
const car = M.car;
const world = car.world;
const SINK = 'http://localhost:5199/?name=';
const V_MAX = 11; // m/s cruise
const BRAKE = 3;
const WHEELBASE = 2.6;
const MAX_STEER = (35 * Math.PI) / 180;
const DECIDE_DIST = 45; // m before the junction the exit is (re)chosen from the icon
const SHOT_WAIT = 60; // s a wanted screenshot holds the car before going on anyway

// ---------- Log ----------

const t0 = performance.now();
const now = () => Math.round((performance.now() - t0) / 100) / 10;
const r1 = (v: number) => Math.round(v * 10) / 10;
const L = {
  orders: [] as any[],
  lies: { fake: 0, detour: 0, spite: 0, door: 0 } as Record<string, number>,
  lieExposed: [] as any[],
  wrongDoor: 0,
  recalcs: 0,
  decisions: {} as Record<string, number>,
  fakeStreets: [] as any[],
  issues: [] as any[],
  lines: [] as { t: number; who: string; text: string }[],
  errors: [] as string[],
  shots: [] as string[],
  landmarks: [] as { t: number; id: string; dist: number; at: { x: number; z: number } }[],
  signs: [] as { t: number; i: number; kind: string; text: string; dist: number }[],
  phases: [] as { t: number; phase: string }[],
  end: null as any,
};
const P = (x: number, z: number) => ({ x: r1(x), z: r1(z) });

// ---------- Fake gamepad (input.ts reads axes[0], buttons[6/7], button 3 = reset) ----------

const pad = {
  id: 'driveqa', index: 0, connected: true, mapping: 'standard', timestamp: 0, axes: [0, 0, 0, 0],
  buttons: Array.from({ length: 17 }, () => ({ value: 0, pressed: false, touched: false })),
};
Object.defineProperty(navigator, 'getGamepads', { configurable: true, value: () => [pad] });
const DEAD = 0.12; // input.ts padDeadzone
function setPad(steer: number, throttle: number, brake: number, reset = false) {
  const s = Math.max(-1, Math.min(1, steer));
  // input.ts: steer = −stick past the deadzone, rescaled.
  pad.axes[0] = s === 0 ? 0 : -Math.sign(s) * (Math.abs(s) * (1 - DEAD) + DEAD);
  pad.buttons[7].value = Math.max(0, Math.min(1, throttle));
  pad.buttons[6].value = Math.max(0, Math.min(1, brake));
  pad.buttons[3].pressed = reset;
}
function key(k: string) {
  const code = /^\d$/.test(k) ? `Digit${k}` : k;
  window.dispatchEvent(new KeyboardEvent('keydown', { key: k, code, bubbles: true }));
  window.dispatchEvent(new KeyboardEvent('keyup', { key: k, code, bubbles: true }));
}

// ---------- Taps on the game's own event streams ----------

let lastFakeHit: { edge: number; followed: boolean; at: number } | null = null;
let lastCmd: { node: number; said: string; meantEdge: number | null; isLie: boolean } | null = null;
function onNav(e: NavEvent) {
  if (e.type === 'command') lastCmd = e.command;
  else if (e.type === 'lie') {
    L.lies[e.kind]++;
    L.issues.push({ t: now(), info: `lie ${e.kind} at node ${e.node}` });
  } else if (e.type === 'lieExposed') L.lieExposed.push({ t: now(), kind: e.kind, caught: e.caught });
  else if (e.type === 'wrongDoor') L.wrongDoor++;
  else if (e.type === 'recalc') L.recalcs++;
  else if (e.type === 'decision') L.decisions[e.outcome] = (L.decisions[e.outcome] ?? 0) + 1;
  else if (e.type === 'fakeRoadHit') lastFakeHit = { edge: e.edge, followed: e.followed, at: performance.now() };
}
function onShift(e: ShiftEvent) {
  if (e.type === 'pickedUp') {
    cur().pickedAt = now();
  } else if (e.type === 'delivered') {
    Object.assign(cur(), { deliveredAt: now(), late: e.result.late, stars: e.result.stars });
  } else if (e.type === 'cancelled') cur().cancelledAt = now();
  else if (e.type === 'shiftEnd') L.end = { t: now(), reason: e.reason };
}
const cur = () => L.orders[L.orders.length - 1] ?? (L.orders.push({}), L.orders[0]);
const nav = game.nav;
const navUpdate = nav.update.bind(nav);
nav.update = (dt: number, c: any) => {
  const ev = navUpdate(dt, c);
  for (const e of ev) onNav(e);
  return ev;
};
const drain = game.shift.drain.bind(game.shift);
game.shift.drain = () => {
  const ev = drain();
  for (const e of ev) onShift(e);
  return ev;
};
const conErr = console.error.bind(console);
console.error = (...a: any[]) => {
  L.errors.push(a.map(String).join(' ').slice(0, 300));
  conErr(...a);
};
addEventListener('error', (e) => L.errors.push(`${e.message} @${e.filename}:${e.lineno}`));
addEventListener('unhandledrejection', (e) => L.errors.push(`unhandled: ${String(e.reason).slice(0, 300)}`));

// ---------- Screenshots on request (the agent takes browser screenshots so the HUD is in them) ----------

let shotWanted: string | null = null;
let shotSince = 0;
const shotDone = new Set<string>();
function want(name: string) {
  if (shotDone.has(name) || shotWanted) return;
  shotWanted = name;
  shotSince = performance.now();
}
export async function nextShot(timeoutMs = 40000) {
  const until = performance.now() + timeoutMs;
  while (!shotWanted && performance.now() < until && running) await new Promise((r) => setTimeout(r, 250));
  return shotWanted;
}
export function ack() {
  if (shotWanted) {
    shotDone.add(shotWanted);
    L.shots.push(shotWanted);
  }
  shotWanted = null;
}

// ---------- Landmark / sign sightings on the normal route (first time ahead of the car, in a sensible range) ----------

const AHEAD = 0.5; // rad off the heading
const seen = new Set<string>();
const ray = new THREE.Raycaster();
let sightTick = 0;
// Line of sight from the camera to a point `up` metres over the landmark centre: nothing hit before its footprint.
function inSight(x: number, z: number, r: number, up: number) {
  const cam: THREE.Camera = M.camera;
  const from = cam.getWorldPosition(new THREE.Vector3());
  const to = new THREE.Vector3(x, from.y + up, z);
  const d = from.distanceTo(to);
  ray.set(from, to.sub(from).normalize());
  ray.camera = cam; // sprites need it
  ray.far = d;
  const hit = ray.intersectObjects(M.scene.children, true).find((h) => (h.object as THREE.Mesh).isMesh && h.object.visible && !h.object.name.startsWith('lm_') && h.distance > 2);
  return !hit || hit.distance > d - r;
}
function sightings(s: { x: number; z: number; heading: number }) {
  if (++sightTick % 20) return;
  const ahead = (x: number, z: number, lo: number, hi: number) => {
    const d = Math.hypot(x - s.x, z - s.z);
    return d > lo && d < hi && angDiff(Math.atan2(x - s.x, z - s.z), s.heading) < AHEAD ? d : 0;
  };
  for (const lm of graph.map.landmarks ?? []) {
    const d = ahead(lm.x, lm.z, lm.r + 10, lm.r + 160);
    if (!d || seen.has(lm.id) || !inSight(lm.x, lm.z, lm.r, lm.r > 30 ? 12 : 4)) continue;
    seen.add(lm.id);
    L.landmarks.push({ t: now(), id: lm.id, dist: r1(d), at: P(s.x, s.z) });
    want(`lm_${lm.id}`);
  }
  (graph.map.signs ?? []).forEach((g: { kind: string; x: number; z: number; lines: string[] }, i: number) => {
    const key = `sign_${i}`;
    const d = ahead(g.x, g.z, 12, 45);
    if (!d || seen.has(key) || !inSight(g.x, g.z, 1, 1)) return;
    seen.add(key);
    L.signs.push({ t: now(), i, kind: g.kind, text: g.lines.join(' / '), dist: r1(d) });
    if (L.signs.filter((x) => x.kind === g.kind).length <= 2) want(`${key}_${g.kind}`);
  });
}

// ---------- Car / graph helpers ----------

const fwd = { x: 0, z: 1 };
function carState() {
  const t = car.body.translation();
  const v = car.body.linvel();
  const r = car.body.rotation();
  fwd.x = 2 * (r.x * r.z + r.w * r.y);
  fwd.z = 1 - 2 * (r.x * r.x + r.y * r.y);
  const l = Math.hypot(fwd.x, fwd.z) || 1;
  fwd.x /= l;
  fwd.z /= l;
  return { x: t.x, y: t.y, z: t.z, v: Math.hypot(v.x, v.z), vLong: v.x * fwd.x + v.z * fwd.z, heading: Math.atan2(fwd.x, fwd.z) };
}
type CS = ReturnType<typeof carState>;
function steerTo(s: CS, tx: number, tz: number, ld: number) {
  const dx = tx - s.x, dz = tz - s.z;
  const alpha = Math.atan2(dx * fwd.z - dz * fwd.x, dx * fwd.x + dz * fwd.z);
  const eff = MAX_STEER * (1 - 0.6 * Math.min(s.v / 30, 1));
  return Math.atan((2 * WHEELBASE * Math.sin(alpha)) / ld) / eff;
}
const legal = (e: RoadEdge, from: number) => !e.oneWay || e.a === from;
const F = RAPIER.QueryFilterFlags;
// Free distance ahead at bumper height along the car's own pitch (anything: traffic, peds, walls), from the nose.
// Upward-facing hits are the road itself (a crest or the foot of a slope), not an obstacle.
function aheadClear(s: CS, max: number): { d: number; agent: boolean } {
  const r = car.body.rotation();
  const dir = { x: 2 * (r.x * r.z + r.w * r.y), y: 2 * (r.y * r.z - r.w * r.x), z: 1 - 2 * (r.x * r.x + r.y * r.y) };
  let best = { d: max, agent: false };
  // Three rays: centre and both front corners (an NPC half in the lane is missed by one centre ray).
  for (const side of [0, -0.85, 0.85]) {
    const o = { x: s.x + dir.x * 2.4 + fwd.z * side, y: s.y + 0.7 + dir.y * 2.4, z: s.z + dir.z * 2.4 - fwd.x * side };
    const hit = world.castRayAndGetNormal(new RAPIER.Ray(o, dir), max, true, F.EXCLUDE_SENSORS, undefined, undefined, car.body);
    if (!hit || hit.normal.y > 0.6 || hit.timeOfImpact >= best.d) continue;
    const b = hit.collider.parent();
    best = { d: hit.timeOfImpact, agent: !!b && !b.isFixed() };
  }
  return best;
}

// ---------- Driver ----------

type Plan = { edge: number; node: number; exit: number; path: Path; idx: number };
let plan: Plan | null = null;
let onEdge: { edge: number; toward: number } | null = null;
type Maneuver = { kind: 'uturn'; t: number; start: number; rev: number; why: string } | { kind: 'unstick'; t: number };
let man: Maneuver | null = null;
let hitCool = 0;
let missedLogged = false, uturnTried = false;
const stuckAt = { x: 0, z: 0 };
let thrSum = 0;
let stuckT = 0, offT = 0, blockedT = 0, passT = 0, staticT = 0;
let fakeVisit: any = null;
let fakeStillT = 0, lastV = 0;
let target = 0; // orders to complete
let running = false;
let lastPhase = '';
let phaseT = 0;
let lastLine: unknown = null;

function exitFor(icon: string, from: number, node: number, edge: number): number | null {
  const n = graph.nodes[node];
  const exits: number[] = n.edges.filter((x: number) => x !== edge && legal(graph.edges[x], node));
  if (!exits.length) return edge; // dead end
  const turnOf = (x: number): Turn => graph.turn(from, node, graph.other(x, node));
  if (icon === 'left' || icon === 'right' || icon === 'straight') {
    const m = exits.filter((x) => turnOf(x) === icon);
    if (m.length) return m[0];
  }
  if (icon === 'uturn') return edge;
  return null;
}
function straightest(from: number, node: number, edge: number): number {
  const n = graph.nodes[node];
  const exits: number[] = n.edges.filter((x: number) => x !== edge && legal(graph.edges[x], node));
  if (!exits.length) return edge;
  const st = exits.find((x) => graph.turn(from, node, graph.other(x, node)) === 'straight');
  // Without a call, lean towards the destination.
  const dest = nav.view().dest;
  if (st !== undefined && !dest) return st;
  if (!dest) return exits[0];
  let best = exits[0], bd = Infinity;
  for (const x of exits) {
    const o = graph.nodes[graph.other(x, node)];
    const d = Math.hypot(o.x - dest.x, o.z - dest.z);
    if (d < bd) [bd, best] = [d, x];
  }
  return best;
}

let lockedGuesses = 0;
function towardDest(from: number, node: number, edge: number, dest: { x: number; z: number } | null): number {
  const exits: number[] = graph.nodes[node].edges.filter((x: number) => x !== edge && legal(graph.edges[x], node) && !graph.edges[x].fake);
  if (!exits.length || !dest) return straightest(from, node, edge);
  const goal = graph.nearestNode(dest.x, dest.z);
  let best = exits[0], bd = Infinity;
  for (const x of exits) {
    const d = graph.edges[x].length + graph.dist(graph.other(x, node), goal);
    if (d < bd) [bd, best] = [d, x];
  }
  return best;
}

function locateEdge(s: CS) {
  const loc = graph.locate(s.x, s.z);
  if (loc.kind !== 'edge') return loc.kind === 'node' ? 'node' : 'off';
  const p = graph.sample(loc.edge, loc.t);
  const e = graph.edges[loc.edge];
  const toward = p.dirX * fwd.x + p.dirZ * fwd.z >= 0 ? e.b : e.a;
  onEdge = { edge: loc.edge, toward };
  return 'edge';
}

function issue(type: string, s: CS, detail: string) {
  L.issues.push({ t: now(), type, ...P(s.x, s.z), edge: onEdge?.edge, detail });
}

function startUturn(s: CS, why: string) {
  man = { kind: 'uturn', t: 0, start: s.heading, rev: 0, why };
  plan = null;
}

function drive(dt: number) {
  const s = carState();
  const where = locateEdge(s);
  const view = nav.view();
  // Collisions worth logging (the game's own hit detection: car.stats.impact of the last step).
  hitCool -= dt;
  if (car.stats.impact >= 7 && hitCool <= 0) {
    hitCool = 1;
    const a = aheadClear(s, 4);
    issue(a.agent ? 'hit-agent' : 'hit', s, `impact ${r1(car.stats.impact)} m/s at ${r1(s.v * 3.6)} km/h`);
  }
  offT = where === 'off' ? offT + dt : 0;
  if (offT > 2) {
    issue('offroad', s, 'off every street/junction for 2 s');
    offT = -30;
  }

  // Fake street visit bookkeeping.
  let e: RoadEdge | null = onEdge ? graph.edges[onEdge.edge] : null;
  // A blocker right at a junction mouth is reached while the car is still inside the junction disc.
  if (where === 'node') {
    const near = graph.edges.find((x: RoadEdge) => x.fake && Math.hypot(x.blockerX - s.x, x.blockerZ - s.z) < 16 && (x.blockerX - s.x) * fwd.x + (x.blockerZ - s.z) * fwd.z > 0.7 * Math.hypot(x.blockerX - s.x, x.blockerZ - s.z));
    if (near) e = near;
  }
  if (e && !e.fake && where === 'edge') fakeVisit = null;
  if (e?.fake && (!fakeVisit || fakeVisit.edge !== e.id)) {
    fakeVisit = { edge: e.id, kind: e.blocker, enteredAt: now(), atMouth: where === 'node', sentByYoldas: lastCmd?.meantEdge === e.id, lie: lastCmd?.meantEdge === e.id && !!lastCmd?.isLie, visibleAt: null as number | null, hit: false, hitKmh: 0 };
    L.fakeStreets.push(fakeVisit);
  }
  if (fakeVisit && !fakeVisit.hit && e && e.id === fakeVisit.edge) {
    // First distance at which a ray from the driver's eye reaches the blocker: before that it reads as a real street.
    const bx = e.blockerX, bz = e.blockerZ;
    const d = Math.hypot(bx - s.x, bz - s.z);
    const by = graph.sample(e.id, e.blockerT).y + 1;
    const dir = { x: bx - s.x, y: by - (s.y + 1.2), z: bz - s.z };
    const l = Math.hypot(dir.x, dir.y, dir.z);
    const h = world.castRay(new RAPIER.Ray({ x: s.x, y: s.y + 1.2, z: s.z }, { x: dir.x / l, y: dir.y / l, z: dir.z / l }), l + 3, true, F.EXCLUDE_DYNAMIC | F.EXCLUDE_KINEMATIC | F.EXCLUDE_SENSORS, undefined, undefined, car.body);
    if (fakeVisit.visibleAt === null && h && h.timeOfImpact > l - 4) fakeVisit.visibleAt = r1(d);
  }
  // The game's fake-hit (impact near the blocker) is the reveal; a car that stopped dead in front of it without the
  // event (soft blocker, slow bump) for 2 s counts as having reached it.
  if (fakeVisit && e && e.id === fakeVisit.edge && !fakeVisit.hit) {
    const db = Math.hypot(e.blockerX - s.x, e.blockerZ - s.z);
    fakeStillT = s.v < 0.5 && db < 12 ? fakeStillT + dt : 0;
    const navHit = lastFakeHit && lastFakeHit.edge === fakeVisit.edge;
    if (navHit || fakeStillT > 2) {
      Object.assign(fakeVisit, { hit: true, gameFakeHit: !!navHit, followed: navHit ? lastFakeHit!.followed : null, distAtStop: r1(db), hitKmh: r1(lastV * 3.6), hitAt: now() });
      want('fake');
      startUturn(s, 'fake street');
    }
  }
  lastV = Math.max(s.v, lastV * 0.9);

  if (shotWanted && performance.now() - shotSince < SHOT_WAIT * 1000 && ['fake', 'pickup', 'dropoff', 'phone'].includes(shotWanted)) {
    setPad(0, 0, 1);
    return;
  }

  if (man) return maneuver(dt, s);

  // Stuck: no speed with the pedal down → back up a bit; three times on one spot → R.
  // Stuck = under 3 m of travel in 6 s with the pedal mostly down (pushing an NPC, wedged on a kerb).
  stuckT += dt;
  thrSum += pad.buttons[7].value * dt;
  if (stuckT > 6) {
    const moved = Math.hypot(s.x - stuckAt.x, s.z - stuckAt.z);
    const pushing = thrSum / stuckT > 0.5;
    stuckT = 0;
    thrSum = 0;
    stuckAt.x = s.x;
    stuckAt.z = s.z;
    if (moved < 3 && pushing) stuckT = 99;
  }
  if (stuckT === 99) {
    issue('stuck', s, `under 3 m in 6 s with the pedal down; ${aheadClear(s, 3).agent ? 'agent ahead' : 'static/none ahead'}`);
    stuckT = 0;
    man = { kind: 'unstick', t: 0 };
    passT = 5; // after backing up, go round whatever it was on the left
    return;
  }

  // Arrival: the pickup / drop-off zone (6 m, under 4 m/s, shift.ts).
  const dest: { x: number; z: number } | null = view.dest;
  if (dest && view.target) {
    const dd = Math.hypot(dest.x - s.x, dest.z - s.z);
    const ahead = (dest.x - s.x) * fwd.x + (dest.z - s.z) * fwd.z;
    // The zone sits in the lane by its curb (Place.x/z): head straight for it only once on its street (or very
    // close), so the car doesn't cut a junction corner to reach a door just round it.
    const dl = graph.locate(dest.x, dest.z);
    const sameStreet = dl.kind === 'edge' && onEdge?.edge === dl.edge;
    if (dd < 30 && (sameStreet || dd < 8) && (String(view.icon).startsWith('arrive') || dd < 14)) {
      // Past the door: carry on to the next junction and let YOLDAŞ route back round the block (as most players do).
      if (ahead < -2 && dd > 5) {
        if (!missedLogged) issue('missed-door', s, `drove past the ${cur().pickedAt ? 'drop-off' : 'pickup'} zone`);
        missedLogged = true;
      } else {
        const vt = dd < 4 ? 0 : Math.min(7, 0.4 * dd);
        setPad(steerTo(s, dest.x, dest.z, Math.max(dd, 4)), s.v < vt ? 0.5 : 0, s.v > vt + 0.5 ? 1 : 0);
        // Screenshot right in the zone, HUD up, before the game takes the package (it needs the car slow in the zone).
        if (dd < 7 && s.v < 4) want(cur().pickedAt ? 'dropoff' : 'pickup');
        return;
      }
    } else missedLogged = false;
  }

  if (view.icon === 'uturn' && where === 'edge' && e && e.width >= 10 && !uturnTried) {
    uturnTried = true;
    return startUturn(s, 'navigator U-turn');
  }
  if (view.icon !== 'uturn') uturnTried = false;

  // Junction choice for the node ahead, from the icon while it's in range.
  if (onEdge && where === 'edge') {
    const { edge, toward } = onEdge;
    const from = graph.other(edge, toward);
    const ne = graph.nodes[toward];
    const dNode = Math.hypot(ne.x - s.x, ne.z - s.z);
    let exit = plan && plan.edge === edge && plan.node === toward ? plan.exit : -1;
    if (dNode < DECIDE_DIST || exit < 0) {
      if (view.locked && lastCmd?.node === toward) {
        // Premium Trial locks the arrow here: guess like a local, the exit with the shortest true way to the target.
        exit = towardDest(from, toward, edge, view.dest);
        lockedGuesses++;
      } else if (lastCmd && lastCmd.node === toward) {
        // The call for this junction: the exit that looks like what YOLDAŞ says (its meant exit if several do).
        let said = String(view.icon === 'none' || view.icon === 'recalc' ? lastCmd.said : view.icon);
        // "Update: left and right swapped" — a player who heard it turns the other way.
        if (game.shift.state.mods.swapLeftRight && (said === 'left' || said === 'right')) said = said === 'left' ? 'right' : 'left';
        const n = graph.nodes[toward];
        const match = n.edges.filter((x: number) => x !== edge && legal(graph.edges[x], toward) && graph.turn(from, toward, graph.other(x, toward)) === said);
        exit = lastCmd.meantEdge !== null && (match.includes(lastCmd.meantEdge) || !match.length) ? lastCmd.meantEdge : match[0] ?? exitFor(said, from, toward, edge) ?? straightest(from, toward, edge);
      } else exit = exitFor('straight', from, toward, edge) ?? straightest(from, toward, edge);
    }
    if (exit === edge && dNode < 12) return startUturn(s, 'U-turn at junction');
    if (!plan || plan.edge !== edge || plan.node !== toward || plan.exit !== exit) {
      const travs: Trav[] = [{ edge, from, to: toward }];
      if (exit !== edge) travs.push({ edge: exit, from: toward, to: graph.other(exit, toward) });
      plan = { edge, node: toward, exit, path: buildPath(travs), idx: 0 };
      plan.idx = nearest(plan.path, s, 0, plan.path.x.length);
    }
    if (!shotDone.has('phone') && view.distance !== null && view.distance < 120 && s.v > 7 && ['left', 'right'].includes(String(view.icon))) want('phone');
  }
  sightings(s);
  if (!plan) return setPad(0, 0.3, 0);
  const p = plan.path;
  plan.idx = nearest(p, s, plan.idx, Math.min(plan.idx + 40, p.x.length));
  // On a roundabout a long lookahead chord cuts across the island.
  const ring = graph.nodes.some((n: any) => n.edges.length >= 5 && Math.hypot(n.x - s.x, n.z - s.z) < n.radius + 6);
  const ld = ring ? 4.5 : Math.max(5, Math.min(13, 4 + 0.6 * s.v));
  const ti = Math.min(plan.idx + Math.round(ld), p.x.length - 1);
  let vt = V_MAX;
  for (let j = plan.idx; j < Math.min(plan.idx + 50, p.x.length); j++) vt = Math.min(vt, Math.sqrt(p.vmax[j] ** 2 + 2 * BRAKE * (j - plan.idx)));
  const a = aheadClear(s, 25);
  // An NPC standing in front for 3 s (junction deadlock, double parking): pass it on the left at walking pace.
  blockedT = a.agent && a.d < 9 && s.v < 1.5 ? blockedT + dt : 0;
  if (blockedT > 3) {
    passT = 4;
    blockedT = 0;
    L.issues.push({ t: now(), info: 'passing a stopped NPC', ...P(s.x, s.z) });
  }
  staticT = !a.agent && a.d < 6 && s.v < 0.5 && !e?.fake ? staticT + dt : 0;
  if (staticT > 4) {
    issue('blocked', s, `static collider ${r1(a.d)} m ahead of the nose, car waiting`);
    staticT = 0;
    man = { kind: 'unstick', t: 0 };
    return;
  }
  let tx = p.x[ti], tz = p.z[ti];
  if (passT > 0) {
    passT -= dt;
    tx += fwd.z * 2.5; // left of travel is (fz, −fx)
    tz -= fwd.x * 2.5;
    vt = Math.min(vt, 4);
  } else if (e?.fake && Math.hypot(e.blockerX - s.x, e.blockerZ - s.z) < 30) {
    vt = Math.min(vt, 7); // obeying the lie: into the blocker at ~25 km/h (the game counts a fake hit by impact)
  } else if (a.d < 25) vt = Math.min(vt, Math.max(0, (a.d - 4) * 0.6));
  if (ti >= p.x.length - 1 && plan.exit === plan.edge) vt = Math.min(vt, 3);
  setPad(steerTo(s, tx, tz, ld), s.v < vt ? Math.min(1, 0.2 + (vt - s.v) * 0.5) : 0, s.v > vt + 1 ? Math.min(1, (s.v - vt) * 0.3) : 0);
}

function nearest(p: Path, s: CS, from: number, to: number) {
  let best = from, bd = Infinity;
  for (let j = from; j < to; j++) {
    const d = (p.x[j] - s.x) ** 2 + (p.z[j] - s.z) ** 2;
    if (d < bd) [bd, best] = [d, j];
  }
  return best;
}

// Three-point turn: stop, full lock forward until blocked or turned, reverse on opposite lock, repeat. 25 s → R.
function maneuver(dt: number, s: CS) {
  const m = man!;
  m.t += dt;
  if (m.kind === 'unstick') {
    setPad(0, 0, s.vLong > 0.5 ? 1 : 0.45); // stop, then back up gently
    if (m.t > 1.8) man = null;
    return;
  }
  const turned = angDiff(s.heading, m.start + Math.PI) < 0.6;
  if (turned) {
    man = null;
    return;
  }
  if (m.t > 25) {
    issue('uturn-failed', s, `${m.why}: 25 s without turning round, R reset`);
    setPad(0, 0, 0, true);
    man = null;
    return;
  }
  if (m.t < 1.5 && s.vLong > 1) return setPad(0, 0, 1);
  if (m.rev > 0) {
    m.rev -= dt;
    return setPad(-1, 0, s.vLong > 0.5 ? 1 : 0.5);
  }
  const front = aheadClear(s, 4).d;
  if (front < 1.2 || (m.t > 3 && s.v < 0.3 && pad.buttons[7].value > 0)) {
    m.rev = 1.4;
    return setPad(-1, 0, 1);
  }
  setPad(1, s.v < 3 ? 0.55 : 0, s.v > 4 ? 0.6 : 0);
}

// ---------- Main loop (own timer; reads the game, sets the pad) ----------

let lastT = performance.now();
function tick() {
  if (!running) return;
  const t = performance.now();
  const dt = Math.min(0.1, (t - lastT) / 1000);
  lastT = t;
  try {
    const st = game.shift.state;
    const phase: string = st.phase;
    if (phase !== lastPhase) {
      L.phases.push({ t: now(), phase });
      lastPhase = phase;
      phaseT = 0;
    }
    phaseT += dt;
    const sub = game.voice.current();
    if (sub && sub !== lastLine) L.lines.push({ t: now(), who: sub.speaker?.label ?? 'YOLDAŞ', text: String(sub.text).replace(/\*/g, '') });
    lastLine = sub;
    const done = L.orders.filter((o) => o.deliveredAt || o.cancelledAt).length;
    if (phase === 'driving') drive(dt);
    else setPad(0, 0, 0);
    if (phaseT > 1.2) {
      if (phase === 'title') key('Enter');
      else if (phase === 'city') key('Enter');
      else if (phase === 'board' && st.offers.length) {
        want('board');
        if (!shotWanted || performance.now() - shotSince > SHOT_WAIT * 1000) {
          if (done >= target) game.shift.state.clock01 = 1; // enough orders: end the shift (dev shortcut)
          else {
            const o = st.offers[0];
            L.orders.push({ startedAt: now(), item: o.item.id, package: o.package, pickup: o.pickup.name?.en, dropoff: o.dropoff.name?.en, routeLength: Math.round(o.routeLength), expected: Math.round(o.expectedTime) });
            key('1');
          }
        }
      } else if (phase === 'update') key('1');
      else if (phase === 'continue') key('Enter');
      else if (phase === 'paused') key('Enter');
      else if (phase === 'shiftEnd') {
        want('shiftend');
        if (!shotWanted) {
          running = false;
          void save();
        }
      }
      if (phase !== 'driving') phaseT = 0;
    }
    if (phase === 'driving' && done >= target && !st.order) game.shift.state.clock01 = 1;
  } catch (err) {
    L.errors.push(`follow: ${(err as Error).stack ?? err}`);
  }
  setTimeout(tick, 16);
}

export function start(orders = 5, skipShots: string[] = []) {
  if (running) return 'running';
  for (const n of skipShots) shotDone.add(n);
  target = orders;
  running = true;
  lastT = performance.now();
  for (const el of [document.querySelector('.lil-gui'), [...document.body.children].at(-1)] as HTMLElement[]) if (el && el.tagName === 'DIV') el.style.display = 'none';
  tick();
  return status();
}
export function stop() {
  running = false;
  setPad(0, 0, 0);
}
export function status() {
  const st = game.shift.state;
  return {
    running, phase: st.phase, clock: r1(st.clock01 * 100), orders: L.orders, lies: L.lies, wrongDoor: L.wrongDoor, recalcs: L.recalcs, decisions: L.decisions,
    fakeStreets: L.fakeStreets, lockedGuesses, issues: L.issues.filter((i) => i.type).slice(-8), errors: L.errors.slice(-5), lines: L.lines.length, shotWanted, man: man?.kind ?? null, icon: nav.view().icon,
  };
}
export async function save(name = 'followqa.json') {
  try {
    await fetch(SINK + name, { method: 'POST', body: JSON.stringify({ when: new Date().toISOString(), url: location.search, lockedGuesses, ...L }, null, 1) });
  } catch {
    /* sink down */
  }
  return name;
}
export const log = L;
