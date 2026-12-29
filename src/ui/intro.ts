import * as THREE from 'three';
import './intro.css';
import type { Car } from '../car';
import type { DriveInput } from '../input';
import type { createChaseCamera } from '../chaseCamera';
import type { createHud } from './hud';
import type { VoiceHold } from '../game/voice';
import type { City, Damage, L10n, OrderOffer, RoadGraph, Screens, TipReason, Turn, Voice } from '../game/types';
import { INTRO, type IntroBeat, type IntroBeatId } from '../game/intro/script';
import {
  BEAT_SECONDS, ROUTES, buildPath, createDriver, introNav, introOffers, introOrder, introShift,
  type Driver,
} from '../game/intro/stage';
import { hourAt, hourText } from '../game/dayHours';
import { RANKS, UNLOCKS } from '../game/progression';
import { QUALITY } from '../quality';
import { getLang, tx } from '../game/lang';
import { playSfx } from '../sfx';
import { el, pic } from './hud';

// The first-launch intro: the real HUD, fed with made-up numbers (game/intro/stage.ts) while the real car
// drives real streets. The voice leads: every cue below is a time in its beat's Turkish clip, and
// stretches with the line when the voice in use is longer or shorter.

const LEAD_IN = 0.06; // s of a new shot before its line
const GAP = 0.16; // s from a line's last word to the next shot
const READ_RATE = 14; // chars/s, for a line without a clip
const MAX_DT = 0.1; // s: the staging never moves further in one frame
const MAX_STALL = 3; // s: the voice plays on through a stalled frame, and the beat catches up with it
const BUMPER = 2; // m from the car's middle to a barrier it has just hit
const SETTLE = 0.4; // s after a cut: a car dropped in at speed smokes its tires
const SKIP_GRACE = 0.6; // s: the press that started the intro must not skip it
const PAD_SKIP = [0, 1, 9]; // A, B, Start
const RING_PAD = 6; // px around the highlighted element
const FAKE_HIT = 4; // m/s of impact that counts as reaching the fake street's end
const UP = new THREE.Vector3(0, 1, 0);

const T = {
  skip: { tr: 'Atla', en: 'Skip' },
  card: { tr: '+1 kart', en: '+1 card' },
  cards: { tr: '+{n} kart', en: '+{n} cards' },
  week: { tr: '{n}. hafta', en: 'Week {n}' },
} satisfies Record<string, L10n>;

export interface IntroDeps {
  root: HTMLElement;
  camera: THREE.PerspectiveCamera;
  car: Car;
  graph: RoadGraph;
  chase: ReturnType<typeof createChaseCamera>;
  voice: Voice & VoiceHold;
  hud: ReturnType<typeof createHud>;
  screens: Screens;
  city: City;
  damage: Damage;
  place(x: number, z: number, heading: number): void; // the car stands there, the world around it solid
  prepareCut?(point: { x: number; z: number } | null): void;
  timeOfDay(hour: number): void;
  setPackage(on: boolean): void;
  setPassenger(on: boolean): void;
  fakeHit(): void; // hit-stop, punch, debris: the game's own reaction to a fake street
  clearFx(): void;
}

export interface Intro {
  sceneId(): string;
  update(dt: number, impact: number): void; // after the physics step
  camera(dt: number): boolean; // true: the intro placed the camera this frame, the chase camera stays off
  input(): DriveInput;
  driving(): boolean; // the physics runs
  still(): boolean;
  setPaused(on: boolean): void;
  skip(): void;
}

interface Beat {
  start(): void;
  cues?: [number, () => void][]; // s in the Turkish clip
  frame?(s: number): void; // s in the Turkish clip
  tail?: number; // s on the shot after the last word
}

const COAST: DriveInput = { steer: 0, throttle: 0, brake: 0, handbrake: false, reset: false };
const STAND: DriveInput = { ...COAST, handbrake: true };
const BRAKE: DriveInput = { ...COAST, brake: 1 };

export function createIntro(d: IntroDeps, opts: { trial: boolean; from: string; done(played: boolean): void }): Intro {
  const { root, camera, car, graph, chase, voice, hud, screens } = d;
  const list = INTRO.filter((b) => opts.trial || b.id !== 'go');
  const offers = introOffers(graph);
  const shift = introShift();
  const nav = introNav();

  // ---------- overlay ----------
  root.classList.add('intro-on');
  const layer = el('div', 'intro', root);
  const ringBox = el('div', 'intro-ring', layer);
  const panel = el('div', 'intro-panel', layer);
  const foot = el('div', 'intro-foot', layer);
  const capBox = el('div', 'intro-cap', foot);
  const subBox = el('div', 'intro-sub', foot);
  el('span', 'sub-who', subBox, 'YOLDAŞ');
  const subText = el('span', 'sub-text', subBox);
  const skipBtn = el('button', 'intro-skip', layer);
  skipBtn.type = 'button';
  el('span', '', skipBtn, `${tx(T.skip)} ›`);
  el('kbd', 'kbd', skipBtn, 'Esc');
  skipBtn.onclick = () => skip();

  let ringSel: string | null = null;
  function ring(sel: string | null) {
    ringSel = sel;
  }
  let ringAt = '';
  function placeRing() {
    const target = ringSel ? root.querySelector(ringSel) : null;
    const r = target?.getBoundingClientRect();
    ringBox.classList.toggle('on', !!r && r.width > 0);
    if (!r || r.width === 0) return;
    const o = root.getBoundingClientRect();
    const at = `left:${r.left - o.left - RING_PAD}px;top:${r.top - o.top - RING_PAD}px;width:${r.width + 2 * RING_PAD}px;height:${r.height + 2 * RING_PAD}px`;
    if (at !== ringAt) ringBox.style.cssText = ringAt = at;
  }
  function caption(text: L10n | null) {
    capBox.classList.remove('on');
    if (!text) return;
    capBox.textContent = tx(text);
    void capBox.offsetWidth; // restarts the pop
    capBox.classList.add('on');
  }

  // ---------- stage ----------
  let beat: IntroBeat = list[0];
  let play: Beat;
  let index = Math.max(list.findIndex((b) => b.id === opts.from), 0) - 1;
  let t = 0; // s since the cut
  let scale = 1; // seconds of this voice per second of the Turkish clip
  let length = 0;
  let said = false;
  let cue = 0;
  let over = -1; // s since the last word, -1 while it is spoken
  let age = 0;
  let paused = false;
  let lastAt = performance.now();
  let ended = false;

  let driver: Driver | null = null;
  let driveT = 0;
  let stand = false;
  let onWall: (() => void) | null = null;
  let shot: ((dt: number) => void) | null = null; // null: the chase camera
  const at = new THREE.Vector3();
  const look = new THREE.Vector3();
  const fwd = new THREE.Vector3();
  const heading = () => {
    fwd.set(0, 0, 1).applyQuaternion(car.model.group.quaternion);
    return Math.atan2(fwd.x, fwd.z);
  };

  // The same path and speed plan drives the shot and predicts its first position.
  // A translated line can change the starting point. Recompute the driver at
  // the cut if the actual voice timing differs from the Turkish reference.
  type Route = keyof typeof ROUTES;
  const shots: Record<Route, [speed: number, at: (nodes: number[]) => number, sec: number, next: Route | null]> = {
    hello: [10, n => n[1], 6.5, 'lie'],
    lie: [12, n => n[2] + graph.edges[80].length / 2 - BUMPER, 2.9, 'dodge'],
    dodge: [12, n => n[2], 1.2, null],
  };
  let upcoming: Route | null = null;
  let prepared: { route: Route; driver: Driver } | null = null;
  function prepare() {
    if (!upcoming || !d.prepareCut) return;
    const route = upcoming;
    upcoming = null;
    const [speed, at, sec] = shots[route];
    const path = buildPath(graph, ROUTES[route]);
    prepared = { route, driver: createDriver(path, speed, { s: at(path.nodeAt), t: sec }) };
    d.prepareCut(prepared.driver.start);
  }
  function drive(route: Route) {
    const [speed, at, sec, next] = shots[route];
    const plan = prepared?.route === route ? prepared.driver : null;
    const path = plan?.path ?? buildPath(graph, ROUTES[route]);
    driver = plan && scale === 1 ? plan : createDriver(path, speed, { s: at(path.nodeAt), t: sec * scale });
    prepared = null;
    upcoming = next;
    d.prepareCut?.(!next && opts.trial ? graph.ftue.spawn : null);
    const s = driver.start;
    d.place(s.x, s.z, s.heading);
    car.body.setLinvel({ x: Math.sin(s.heading) * s.speed, y: 0, z: Math.cos(s.heading) * s.speed }, true);
    chase.snap();
    nav.dest = { x: path.x[path.x.length - 1], z: path.z[path.z.length - 1] };
    driveT = 0;
    stand = false;
    shot = null;
    onWall = null;
  }
  // The phone's arrow for the next junction ahead: turns[k - 1] belongs to node k of the route, the last one repeats.
  function guide(...turns: Turn[]) {
    if (!driver) return;
    const { nodeAt } = driver.path;
    const next = nodeAt.findIndex((m, i) => i > 0 && m > driver!.at() - 3);
    const k = next < 0 ? nodeAt.length - 1 : next;
    nav.icon = turns[Math.min(k, turns.length) - 1];
    nav.distance = Math.max(nodeAt[k] - driver.at(), 0);
    nav.distanceText = `${Math.round(nav.distance / 5) * 5} m`;
  }
  function tip(delta: number, reason: TipReason, safe = 0) {
    shift.order!.tip += delta;
    shift.safe += safe;
    hud.event({ type: 'tip', value: shift.order!.tip, delta, reason });
    if (safe !== 0) hud.event({ type: 'safe', value: shift.safe, delta: safe, reason: safe > 0 ? 'cut' : 'caught' });
    if (delta < 0) playSfx('stamp', 0.6);
  }
  const clearHud = () => hud.event({ type: 'phase', phase: 'title' });

  // The car from ahead, a little to its side, drifting past it.
  function frontShot() {
    let s = 0;
    shot = (dt) => {
      s += dt;
      const g = car.model.group;
      const h = heading() + 0.42 - s * 0.06;
      at.set(g.position.x + Math.sin(h) * 6.4, g.position.y + 1.5 + s * 0.08, g.position.z + Math.cos(h) * 6.4);
      camera.position.copy(at);
      camera.up.copy(UP);
      camera.lookAt(look.copy(g.position).setY(g.position.y + 0.95));
      camera.fov = 42;
      camera.updateProjectionMatrix();
    };
  }

  // Behind the car, turning towards the fake street on its right as it drives past.
  function passShot() {
    let s = 0;
    let h = heading();
    shot = (dt) => {
      s += dt;
      h += Math.atan2(Math.sin(heading() - h), Math.cos(heading() - h)) * Math.min(dt * 4, 1);
      const yaw = h - 0.15 - 0.75 * THREE.MathUtils.smoothstep(s, 0.2, 1.9);
      const p = car.model.group.position;
      at.set(p.x - Math.sin(yaw) * 7.4, p.y + 3.1, p.z - Math.cos(yaw) * 7.4);
      camera.position.copy(at);
      camera.up.copy(UP);
      camera.lookAt(look.set(p.x + Math.sin(yaw) * 6, p.y + 0.9, p.z + Math.cos(yaw) * 6));
      camera.fov = 58;
      camera.updateProjectionMatrix();
    };
  }

  // ---------- own panels ----------
  function cargo(offer: OrderOffer) {
    const box = panel.querySelector<HTMLElement>('.intro-cargo') ?? el('div', 'intro-cargo', panel);
    const card = el('div', 'intro-cargo-card', box);
    pic(offer.item.icon, '📦', 'intro-cargo-img', card);
    playSfx('stamp', 0.5);
  }
  function ladder() {
    panel.textContent = '';
    const box = el('div', 'intro-ladder', panel);
    return RANKS.map((r, i) => {
      const row = el('div', 'intro-rung', box);
      row.style.setProperty('--i', String(i));
      el('span', 'intro-rung-pts num', row, i ? tx(T.week, { n: i }) : '');
      el('span', 'intro-rung-name', row, tx(r.name));
      const gains = el('span', 'intro-rung-gains', row);
      const cards = UNLOCKS[i].filter((u) => u.kind === 'card').length;
      if (cards) el('span', 'intro-gain', gains, tx(cards === 1 ? T.card : T.cards, { n: cards }));
      return row;
    });
  }

  const beats: Record<IntroBeatId, Beat> = {
    hello: {
      start() {
        shift.clock01 = 0.08;
        drive('hello');
        ring('.hud-phone');
        caption(beat.captions[0]);
      },
      cues: [
        [2.05, () => {
          ring(null);
          shift.phase = 'title'; // no HUD on the beauty shot
          frontShot();
        }],
        [2.55, () => {
          d.setPackage(true);
          cargo(offers[0]);
        }],
        [3.35, () => {
          d.setPackage(false);
          d.setPassenger(true);
          cargo(offers[2]);
        }],
      ],
      frame() {
        guide('straight');
      },
    },
    lie: {
      start() {
        panel.textContent = '';
        d.setPassenger(false);
        shift.phase = 'driving';
        shift.clock01 = 0.3;
        shift.order = { ...introOrder(offers[1]), tip: 54 };
        drive('lie');
        onWall = () => {
          hud.event({ type: 'fakeRoadHit', edge: 80, first: true, followed: true });
          d.fakeHit();
        };
        ring('.hud-phone');
      },
      cues: [
        [2.3, () => ring(null)],
        [3.3, hitWall],
        [3.7, () => {
          tip(-27, 'lie', 27);
          ring('.chip-safe');
          caption(beat.captions[0]);
        }],
      ],
      frame(s) {
        nav.glitch = s < 0.8;
        guide('straight', 'right');
      },
      tail: 0.4,
    },
    catch: { // the same street again, not taken this time
      start() {
        clearHud();
        shift.phase = 'driving';
        shift.clock01 = 0.35;
        shift.order ??= { ...introOrder(offers[1]), tip: 27 }; // started here (dev)
        drive('dodge');
        passShot();
        ring('.hud-phone');
      },
      cues: [
        [1.5, () => {
          tip(25, 'dodge', -20);
          ring('.chip-tip');
          caption(beat.captions[0]);
        }],
      ],
      frame(s) {
        nav.glitch = s < 0.5;
        guide('straight', 'right', 'straight');
      },
      tail: 0.6,
    },
    top: {
      start() {
        clearHud();
        shift.phase = 'title';
        for (const row of ladder()) row.classList.add('still');
        panel.querySelector('.intro-rung:last-child')!.classList.add('now');
        caption(beat.captions[0]);
      },
      cues: [
        [3.1, () => {
          pic('ui/yoldas/annoyed.png', '😠', 'intro-face', panel);
          playSfx('stamp', 0.6);
        }],
      ],
    },
    go: {
      start() {
        panel.textContent = '';
        shift.phase = 'title';
        shift.clock01 = 0;
        const s = graph.ftue.spawn;
        d.place(s.x, s.z, s.heading);
        chase.snap();
        driver = null;
        stand = true;
        shot = null;
        caption(beat.captions[0]);
      },
    },
  };

  // The barrier the shot ends at. Called on impact, and by a cue in case the car was held up short of it.
  function hitWall() {
    const hit = onWall;
    onWall = null;
    if (!hit) return;
    stand = true;
    hit();
  }
  // ---------- running ----------
  const lineOpts = (b: IntroBeat) => ({ mood: b.mood });
  function next() {
    index++;
    if (index >= list.length) return finish(true);
    beat = list[index];
    play = beats[beat.id];
    length = voice.beatSeconds(beat.line, lineOpts(beat)) ?? beat.line[getLang()].length / READ_RATE;
    scale = length / BEAT_SECONDS[beat.id];
    t = 0;
    cue = 0;
    over = -1;
    said = false;
    ring(null);
    caption(null);
    play.start();
    for (const b of list.slice(index, index + 3)) voice.prefetchBeat(b.line, lineOpts(b));
  }

  function finish(played = false) {
    if (ended) return;
    ended = true;
    voice.stop();
    clearHud();
    d.damage.reset();
    d.setPackage(false);
    d.setPassenger(false);
    chase.snap();
    layer.remove();
    root.classList.remove('intro-on');
    opts.done(played);
  }
  function skip() {
    if (age >= SKIP_GRACE) finish();
  }
  let padHeld = true; // a button still down from before the intro is not a press
  function pollPad() {
    const held = [...navigator.getGamepads()].some((g) => g?.connected && PAD_SKIP.some((b) => g.buttons[b]?.pressed));
    if (held && !padHeld) skip();
    padHeld = held;
  }

  d.city.setDensity(0);
  voice.hold(true);
  const ranks = () => QUALITY.direct && beat.id === 'top';
  next();

  return {
    update(rawDt, impact) {
      if (ended) return;
      const dt = paused ? 0 : Math.min((performance.now() - lastAt) / 1000, MAX_STALL);
      lastAt = performance.now();
      const step = Math.min(rawDt, dt, MAX_DT);
      age += dt;
      pollPad();
      if (ended) return;
      placeRing(); // first: once this frame's texts are written, measuring would force a layout of its own
      if (!paused) {
        // Plan on the tick after the cut, never in the middle of placing the car.
        prepare();
        t += dt;
        driveT += step;
        if (driver && driveT < SETTLE) d.clearFx();
        if (!said && t >= LEAD_IN) {
          said = true;
          voice.sayBeat(beat.line, lineOpts(beat));
        }
        const s = (t - LEAD_IN) / scale;
        while (play.cues && cue < play.cues.length && s >= play.cues[cue][0]) play.cues[cue++][1]();
        play.frame?.(s);
        if (impact > FAKE_HIT && driveT > SETTLE) hitWall();
      }
      voice.update(step);
      if (!paused && said) {
        // The line is over once the voice is done with it; the upper bound only matters if it never ends.
        if (over < 0 && ((t > length && !voice.speaking()) || t > length * 1.6 + 2)) over = 0;
        else if (over >= 0) over += dt;
        if (over >= (play.tail ?? 0) + GAP && cue >= (play.cues?.length ?? 0)) next(); // before the HUD draws: no frame of the old beat
        if (ended) return;
      }
      const p = car.model.group.position;
      nav.car = { x: p.x, z: p.z, heading: heading() };
      const v = car.body.linvel();
      if (!ranks()) d.city.update(step, {
        x: p.x, z: p.z, vx: v.x, vz: v.z, heading: nav.car.heading, speed: car.stats.speed, impact: 0, drifting: false, beta: 0, driftTime: 0,
      }, false);
      d.damage.update(step, 0, shift.health);
      const hour = hourAt(shift.hours, shift.clock01);
      shift.clockText = hourText(hour);
      d.timeOfDay(hour);
      const sub = voice.current();
      hud.update({ nav, subtitle: sub, shift, speedKmh: car.stats.speed * 3.6 });
      screens.render(shift);
      subBox.classList.toggle('on', !!sub);
      if (sub && subText.textContent !== sub.text) subText.textContent = sub.text;
    },
    camera(dt) {
      if (!shot) return false;
      shot(paused ? 0 : Math.min(dt, MAX_DT));
      return true;
    },
    input() {
      if (stand || !driver) return car.stats.speed > 1.5 ? BRAKE : STAND; // the brake at a standstill is reverse
      const p = car.body.translation();
      return driver.drive(driveT, { x: p.x, z: p.z, heading: heading(), speed: car.stats.speed });
    },
    sceneId: () => beat.id,
    driving: () => !paused && !ended && !ranks(),
    still: ranks,
    setPaused(on) {
      if (on === paused || ended) return;
      paused = on;
      lastAt = performance.now();
      voice.setPaused(on);
    },
    skip,
  };
}
