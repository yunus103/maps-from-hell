import * as THREE from 'three';
import './intro.css';
import type { Car } from '../car';
import type { DriveInput } from '../input';
import type { createChaseCamera } from '../chaseCamera';
import type { createGarage } from './garage';
import type { createHud } from './hud';
import type { VoiceHold } from '../game/voice';
import type { City, Damage, L10n, OrderOffer, RoadGraph, Screens, Turn, Voice, YoldasMood } from '../game/types';
import type { VehicleId } from '../game/vehicles';
import { INTRO, type IntroBeat, type IntroBeatId } from '../game/intro/script';
import {
  BEAT_SECONDS, ROUTES, buildPath, createDriver, introNav, introOffers, introOrder, introProgress, introShift, introSummary,
  type Driver,
} from '../game/intro/stage';
import { clockText } from '../game/shift';
import { RANKS, UNLOCKS } from '../game/progression';
import { VEHICLES } from '../game/vehicles';
import { loadVehicleModel } from '../carModel';
import { getLang, tx } from '../game/lang';
import { playSfx } from '../sfx';
import { el, pic } from './hud';

// The first-launch intro: the real HUD, order board, end slip and garage, fed with made-up numbers (game/intro/stage.ts)
// while the real car drives real streets. The voice leads: every cue below is a time in its beat's Turkish clip, and
// stretches with the line when the voice in use is longer or shorter.

const LEAD_IN = 0.06; // s of a new shot before its line
const GAP = 0.16; // s from a line's last word to the next shot
const READ_RATE = 14; // chars/s, for a line without a clip
const MAX_DT = 0.1; // s: the staging never moves further in one frame
const MAX_STALL = 3; // s: the voice plays on through a stalled frame, and the beat catches up with it
const SETTLE = 0.4; // s after a cut: a car dropped in at speed smokes its tires
const SKIP_GRACE = 0.6; // s: the press that started the intro must not skip it
const PAD_SKIP = [0, 1, 9]; // A, B, Start
const RING_PAD = 6; // px around the highlighted element
const FAKE_HIT = 4; // m/s of impact that counts as reaching the fake street's end
const SHOWROOM: VehicleId[] = ['moto', 'minivan', 'taxi'];
const WARM_MS = 4000; // the cover never waits longer for the showroom's vehicles
const UP = new THREE.Vector3(0, 1, 0);

const T = {
  skip: { tr: 'Geç', en: 'Skip' },
  hesitate: { tr: '“Şey…”', en: '“Uhh…”' },
  polite: { tr: '“…önerebilirim”', en: '“I would suggest…”' },
  precise: { tr: '237,4 m', en: '237.4 m' },
  glitch: { tr: 'Titreyen ok', en: 'Glitching arrow' },
  card: { tr: '+1 kart', en: '+1 card' },
  cards: { tr: '+{n} kart', en: '+{n} cards' },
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
  garage: ReturnType<typeof createGarage>;
  city: City;
  damage: Damage;
  place(x: number, z: number, heading: number): void; // the car stands there, the world around it solid
  timeOfDay(clock01: number): void;
  setPackage(on: boolean): void;
  setPassenger(on: boolean): void;
  fakeHit(): void; // hit-stop, punch, debris: the game's own reaction to a fake street
  clearFx(): void;
  poof(): void; // an order gone wrong
}

export interface Intro {
  update(dt: number, impact: number): void; // after the physics step
  camera(dt: number): boolean; // true: the intro placed the camera this frame, the chase camera stays off
  input(): DriveInput;
  driving(): boolean; // the physics runs
  setPaused(on: boolean): void;
  skip(): void;
}

// Behind the cover: the garage builds its scene and shaders and each vehicle it will show, so the beat has no hitch.
export async function warmIntro(root: HTMLElement, garage: IntroDeps['garage']) {
  const models = SHOWROOM.map((id) => VEHICLES[id].model).filter((m) => m !== null);
  await Promise.race([Promise.all(models.map(loadVehicleModel)), new Promise((r) => setTimeout(r, WARM_MS))]);
  root.classList.add('intro-hide-garage');
  garage.open('vehicles');
  for (const id of SHOWROOM) {
    garage.show(id);
    await new Promise((r) => setTimeout(r, 60));
  }
  garage.close();
  root.classList.remove('intro-hide-garage');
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
  const { root, camera, car, graph, chase, voice, hud, screens, garage } = d;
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
  function placeRing() {
    const target = ringSel ? root.querySelector(ringSel) : null;
    const r = target?.getBoundingClientRect();
    ringBox.classList.toggle('on', !!r && r.width > 0);
    if (!r || r.width === 0) return;
    const o = root.getBoundingClientRect();
    Object.assign(ringBox.style, {
      left: `${r.left - o.left - RING_PAD}px`, top: `${r.top - o.top - RING_PAD}px`,
      width: `${r.width + 2 * RING_PAD}px`, height: `${r.height + 2 * RING_PAD}px`,
    });
  }
  function caption(text: L10n | null) {
    capBox.classList.remove('on');
    if (!text) return;
    capBox.textContent = tx(text);
    void capBox.offsetWidth; // restarts the pop
    capBox.classList.add('on');
  }
  const mode = (cls: string, on: boolean) => void root.classList.toggle(cls, on);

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
  let shot: ((dt: number) => void) | null = null; // null: the chase camera
  const at = new THREE.Vector3();
  const look = new THREE.Vector3();
  const fwd = new THREE.Vector3();
  const heading = () => {
    fwd.set(0, 0, 1).applyQuaternion(car.model.group.quaternion);
    return Math.atan2(fwd.x, fwd.z);
  };

  // A hard cut to a car already driving `route`; it reaches metre `at` of the route `inSec` seconds from now.
  function drive(route: keyof typeof ROUTES, speed: number, atM: (nodeAt: number[]) => number, inSec: number) {
    const path = buildPath(graph, ROUTES[route]);
    driver = createDriver(path, speed, { s: atM(path.nodeAt), t: inSec * scale });
    const s = driver.start;
    d.place(s.x, s.z, s.heading);
    car.body.setLinvel({ x: Math.sin(s.heading) * s.speed, y: 0, z: Math.cos(s.heading) * s.speed }, true);
    chase.snap();
    driveT = 0;
    stand = false;
    shot = null;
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
  function multiplier(value: number, reason: 'truth' | 'dodge' | 'lie' | 'ignored') {
    const delta = value - shift.multiplier;
    shift.multiplier = value;
    hud.event({ type: 'multiplier', value, delta, reason });
    playSfx(delta > 0 ? 'coin' : 'stamp', 0.6);
  }
  function mood(level: YoldasMood) {
    nav.mood = level;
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

  // ---------- own panels ----------
  function cargo(offer: OrderOffer) {
    const box = panel.querySelector<HTMLElement>('.intro-cargo') ?? el('div', 'intro-cargo', panel);
    const card = el('div', 'intro-cargo-card', box);
    pic(offer.item.icon, '📦', 'intro-cargo-img', card);
    playSfx('stamp', 0.5);
  }
  function tells() {
    panel.textContent = '';
    const box = el('div', 'intro-tells', panel);
    return ([T.hesitate, T.polite, T.precise, T.glitch] as L10n[]).map((text, i) => {
      const card = el('div', 'intro-tell', box);
      el('span', 'intro-tell-n', card, String(i + 1));
      el('span', '', card, tx(text));
      return card;
    });
  }
  function ladder() {
    panel.textContent = '';
    const box = el('div', 'intro-ladder', panel);
    return RANKS.map((r, i) => {
      const row = el('div', 'intro-rung', box);
      row.style.setProperty('--i', String(i));
      el('span', 'intro-rung-pts num', row, `★ ${r.points}`);
      el('span', 'intro-rung-name', row, tx(r.name));
      const gains = el('span', 'intro-rung-gains', row);
      let cards = 0;
      for (const u of UNLOCKS[i]) {
        if (u.kind === 'vehicle') el('span', 'intro-gain is-car', gains, `${VEHICLES[u.id].emoji} ${tx(VEHICLES[u.id].name)}`);
        else if (u.kind === 'card') cards++;
      }
      if (cards) el('span', 'intro-gain', gains, tx(cards === 1 ? T.card : T.cards, { n: cards }));
      return row;
    });
  }

  function slip(reason: 'time' | 'towed') {
    shift.summary = { ...introSummary(reason), progress: reason === 'time' ? introProgress() : undefined };
    shift.phase = 'shiftEnd';
    stand = true;
  }

  const beats: Record<IntroBeatId, Beat> = {
    hello: {
      start() {
        shift.clock01 = 0.08;
        drive('hello', 10, (n) => n[1], 6.5);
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
    board: {
      start() {
        panel.textContent = '';
        d.setPassenger(false);
        shift.clock01 = 0;
        shift.offers = offers;
        shift.phase = 'board';
        stand = true;
        ring('.scr-board .head-meta > :first-child');
        caption(beat.captions[0]);
      },
      cues: [
        [1.6, () => ring('.scr-board .ticket:nth-child(1)')],
        [2.5, () => {
          mode('intro-pick', true);
          playSfx('stamp', 0.7);
        }],
        [3.3, () => {
          mode('intro-pick', false);
          shift.offers = [];
          shift.phase = 'driving';
          shift.order = introOrder(offers[0]);
          nav.dest = offers[0].dropoff;
          drive('board', 11, (n) => n[1], 2.4);
          ring('.order-tip');
          caption(beat.captions[1]);
        }],
        [6.0, () => {
          ring(null);
          shift.order = null;
          shift.rating = 4.4;
          hud.event({ type: 'cancelled' });
          d.poof();
          stand = true;
        }],
      ],
      frame(s) {
        guide('left', 'straight');
        if (!shift.order) return;
        const k = Math.min(Math.max((s - 3.5) / 2.2, 0), 1);
        const { offer } = shift.order;
        shift.order.tipNow = offer.tipMax * (1 - k);
        shift.order.elapsed = offer.expectedTime * (1 + k * 0.95);
        shift.clock01 = 0.03 + k * 0.12;
      },
    },
    fired: {
      start() {
        clearHud();
        shift.clock01 = 0.3;
        shift.money = 180;
        drive('fired', 11, (n) => n[1], 3.4);
        ring('.st-rating');
        caption(beat.captions[0]);
      },
      cues: [
        [0.45, () => rate(3.9)],
        [0.95, () => rate(3.4)],
        [1.45, () => rate(2.9)],
        [2.2, () => {
          ring('.st-health');
          caption(beat.captions[1]);
        }],
        [2.35, () => crash(58)],
        [2.95, () => crash(24)],
        [3.5, () => crash(0)],
        [4.05, () => {
          ring(null);
          slip('towed');
        }],
      ],
      frame() {
        guide('straight');
      },
      tail: 0.3,
    },
    trust: {
      start() {
        d.damage.reset();
        shift.phase = 'driving';
        shift.rating = 4.8;
        shift.health = 100;
        shift.money = 240;
        shift.clock01 = 0.42;
        shift.order = introOrder(offers[1]);
        nav.dest = offers[1].dropoff;
        drive('trust', 11, (n) => n[3], 4.3);
        ring('.hud-phone');
        caption(beat.captions[0]);
      },
      cues: [
        [2.3, () => {
          ring('.chip-trust');
          multiplier(1.25, 'truth');
        }],
        [4.9, () => {
          multiplier(1.5, 'truth');
          shift.money = 385;
        }],
      ],
      frame() {
        guide('straight', 'straight', 'right', 'straight');
      },
      tail: 0.1,
    },
    lie: {
      start() {
        shift.multiplier = 2.25;
        shift.clock01 = 0.55;
        drive('lie', 12, (n) => n[2] + FAKE_END, 3.4);
        ring('.hud-phone');
        hitDone = false;
      },
      cues: [
        [1.9, () => ring(null)],
        [3.75, () => hitWall()], // in case the car was held up short of the barrier
        [3.95, () => {
          multiplier(1, 'lie');
          ring('.chip-trust');
          caption(beat.captions[0]);
        }],
        [5.2, () => {
          clearHud();
          shift.clock01 = 0.6;
          drive('dodge', 12, (n) => n[1], 1.05);
          ring('.hud-phone');
          caption(null);
        }],
        [6.45, () => {
          multiplier(1.25, 'dodge');
          ring('.chip-trust');
          caption(beat.captions[1]);
        }],
      ],
      frame(s) {
        nav.glitch = s < 1.9 || (s > 5.2 && s < 6.4);
        if (s < 5.2) {
          guide('straight', 'right');
          if (hitDone) stand = true;
        } else guide('left', 'straight');
      },
      tail: 0.45,
    },
    tells: {
      start() {
        clearHud();
        shift.clock01 = 0.68;
        shift.multiplier = 1.25;
        nav.glitch = false;
        drive('tells', 9.5, (n) => n[1], 9);
        mode('intro-phone', true);
        cards = tells();
        caption(beat.captions[0]);
      },
      cues: [
        [2.0, () => tell(0)],
        [3.3, () => tell(1)],
        [4.4, () => tell(2)],
        [6.7, () => tell(3)],
        [8.0, () => {
          nav.glitch = false;
          for (const c of cards) c.classList.remove('now');
        }],
      ],
      frame(s) {
        guide('left');
        if (s >= 4.4 && s < 6.7) nav.distanceText = tx(T.precise);
        nav.glitch = s >= 6.7 && s < 8;
      },
    },
    mood: {
      start() {
        mode('intro-phone', false);
        panel.textContent = '';
        shift.clock01 = 0.8;
        shift.multiplier = 1.5;
        drive('mood', 11, (n) => n[1], 1.5);
        ring('.hud-phone');
      },
      cues: [
        [2.0, () => {
          multiplier(1, 'ignored');
          ring('.chip-trust');
          caption(beat.captions[0]);
        }],
        [3.1, () => {
          mode('intro-phone', true);
          ring('.phone-screen');
          mood(1);
        }],
        [3.75, () => mood(2)],
        [4.45, () => {
          mood(3);
          caption(beat.captions[1]);
        }],
        [8.95, () => caption(beat.captions[2])],
        [9.45, () => mood(2)],
        [9.85, () => mood(1)],
        [10.25, () => mood(0)],
      ],
      frame() {
        guide('right', 'uturn', 'left');
      },
      tail: 1.15,
    },
    wallet: {
      start() {
        clearHud();
        mode('intro-phone', false);
        shift.clock01 = 1;
        slip('time');
        caption(beat.captions[0]);
        mode('intro-hide-garage', true); // loads its stage behind the slip
        garage.open('vehicles');
      },
      cues: [
        [0.8, () => ring('.slip-row.total')], // the slip has unrolled
        [2.6, () => ring('.slip-row.neg')],
        [4.5, () => {
          ring(null);
          mode('intro-hide-garage', false);
          caption(beat.captions[1]);
          playSfx('whoosh', 0.6);
        }],
        ...SHOWROOM.map((id, i): [number, () => void] => [4.95 + i * 0.85, () => garage.show(id)]),
      ],
      tail: 0.6,
    },
    ranks: {
      start() {
        garage.close();
        ring('.rank-panel');
        caption(beat.captions[0]);
      },
      cues: [
        [2.1, () => {
          ring(null);
          shift.phase = 'title'; // off the slip
          ladder();
          playSfx('whoosh', 0.6);
        }],
      ],
    },
    top: {
      start() {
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

  const FAKE_END = graph.nodes[55].radius + 14; // m into the fake street at which the bumper meets the barrier
  const FAKE_EDGE = 80;
  let hitDone = false;
  function hitWall() {
    if (hitDone) return;
    hitDone = true;
    hud.event({ type: 'fakeRoadHit', edge: FAKE_EDGE, first: true, followed: true });
    d.fakeHit();
  }
  function rate(v: number) {
    shift.rating = v;
    playSfx('stamp', 0.4);
  }
  function crash(health: number) {
    hud.hit(shift.health - health);
    shift.health = health;
    chase.kick(0.3);
    playSfx('crunch_heavy', 0.7);
  }
  let cards: HTMLElement[] = [];
  function tell(i: number) {
    cards.forEach((c, k) => {
      if (k === i) c.classList.add('on');
      c.classList.toggle('now', k === i);
    });
    playSfx('stamp', 0.4);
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
    garage.close();
    clearHud();
    d.damage.reset();
    d.setPackage(false);
    d.setPassenger(false);
    chase.snap();
    layer.remove();
    root.classList.remove('intro-on', 'intro-phone', 'intro-pick', 'intro-hide-garage');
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
      if (!paused) {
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
        if (beat.id === 'lie' && impact > FAKE_HIT && s > 2.4 && s < 3.95) hitWall();
      }
      voice.update(step);
      const p = car.model.group.position;
      nav.car = { x: p.x, z: p.z, heading: heading() };
      const v = car.body.linvel();
      d.city.update(step, {
        x: p.x, z: p.z, vx: v.x, vz: v.z, heading: nav.car.heading, speed: car.stats.speed, impact: 0, drifting: false, beta: 0, driftTime: 0,
      }, false);
      d.damage.update(step, 0, shift.health);
      shift.clockText = clockText(shift.clock01);
      d.timeOfDay(shift.clock01);
      const sub = voice.current();
      hud.update({ nav, subtitle: sub, shift, speedKmh: car.stats.speed * 3.6 });
      screens.render(shift);
      subBox.classList.toggle('on', !!sub);
      if (sub && subText.textContent !== sub.text) subText.textContent = sub.text;
      placeRing();
      if (paused || !said) return;
      // The line is over once the voice is done with it; the bounds only matter if it never starts or never ends.
      if (over < 0 && ((t > length * 0.9 && !voice.speaking()) || t > length * 1.6 + 2)) over = 0;
      else if (over >= 0) over += dt;
      if (over >= (play.tail ?? 0) + GAP) next();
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
    driving: () => !paused && !ended,
    setPaused(on) {
      if (on === paused || ended) return;
      paused = on;
      voice.setPaused(on);
    },
    skip,
  };
}
