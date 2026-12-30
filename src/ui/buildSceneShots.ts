// The seven scenes themselves: where the camera is, what moves, what is heard. Metres and seconds; the car stands in the
// middle with its nose to +z. Who draws and plays all this: buildScenePlayer.ts.
import * as THREE from 'three';
import { BAY, STACKS, STAND, STAND_LIFT, openBay, setContour, setLamps, setNoseEdge, setPaintEdge, setSweep, setWet } from '../buildLook';
import { propMesh, ramMesh } from '../buildProps';
import { socketOf } from '../carModel';
import { pipeMouths } from '../partsModel';
import type { BuildState, BuildStep } from '../game/builds';
import type { EngineVoice } from '../audio';
import type { SetId } from './buildSceneFiles';
import type { SceneCue } from './buildSceneSound';
import { ENGINE_HOOK, HUBCAP_R, chain, engineBay, hubcap, oilDrum, teaGlass, vEight } from './buildSceneProps';
import type { World } from './buildSceneStage';

/** From this moment: [s, camera x y z, looks at x y z, fov], flown through smoothly. The next shot is a cut. */
export type Key = [t: number, px: number, py: number, pz: number, lx: number, ly: number, lz: number, fov: number];
export interface Shot { from: number; keys: Key[] }

export interface Director {
  sound(id: SceneCue): void;
  horn(): void;
  engine(): EngineVoice | null;
  /** A jolt of the camera; 1 is a car falling off its blocks. */
  jolt(k: number): void;
  /** Holds the scene's clock at `at` until the colour is picked; the paint takes it from there. */
  color(): string;
  picked(): boolean;
  phone(on: boolean): void;
  black(k: number): void; // 0..1 over the picture
}

export interface Run {
  cues: [at: number, () => void][];
  frame(t: number, dt: number): void;
  hold?: number; // the clock waits here for the colour
  idle?(dt: number): void; // while it does
}
export interface Script {
  set: SetId;
  before(car: BuildState): BuildState; // as it stood the day before
  length: number;
  shots: Shot[];
  tall: Shot[]; // on an upright phone
  run(w: World, d: Director): Run;
}

// ---------- small tools ----------
const clamp = (x: number) => Math.min(1, Math.max(0, x));
const span = (t: number, a: number, b: number) => clamp((t - a) / (b - a));
const smooth = (k: number) => k * k * (3 - 2 * k);
const lerp = (a: number, b: number, k: number) => a + (b - a) * k;
const out = (k: number) => 1 - (1 - k) ** 3;
const rnd = (a: number, b: number) => a + Math.random() * (b - a);
/** A spring let go at 0 with a push: swings about 0 and dies. */
const spring = (t: number, rate: number, die: number) => (t <= 0 ? 0 : Math.sin(t * rate) * Math.exp(-t * die));

const DUST = 0xc9ab86;
const SMOKE = 0x6b6660;

/** The car's body on its springs: down by `y`, pitched and rolled (rad). The wheels stay where they are. */
function settle({ car }: World, homes: THREE.Vector3[], y: number, pitch = 0, roll = 0) {
  car.body.position.y = y;
  car.body.rotation.set(pitch, 0, roll);
  car.wheels.forEach(({ pivot }, i) => (pivot.position.y = homes[i].y - y + homes[i].z * pitch - homes[i].x * roll));
}
const homesOf = ({ car }: World) => car.wheels.map(({ pivot }) => pivot.position.clone());
const UP = new THREE.Vector3(0, 1, 0);
const LAMPS: [number, number, number][] = [[0.70, 0.67, 1.90], [-0.70, 0.67, 1.90]];
const TAILS: [number, number, number][] = [[0.61, 0.835, -2.13], [-0.61, 0.835, -2.13]];
/** Lamps with the shine around them; 1 is on, more is a flare. */
function lampsOf(w: World) {
  const glow = (at: number[], color: number, size: number) => {
    const g = { at: new THREE.Vector3(...at), size, color, alpha: 0 };
    w.fx.glows.push(g);
    return { g, at };
  };
  const front = LAMPS.map((p) => glow(p, 0xffe9bd, 0.9));
  const rear = TAILS.map((p) => glow(p, 0xff2a14, 0.7));
  return (f: number, r: number) => {
    setLamps(w.car, f, r);
    const { position, rotation } = w.car.group;
    for (const [list, k, size] of [[front, f, 0.9], [rear, r, 0.7]] as const) {
      for (const { g, at } of list) {
        g.at.set(at[0], 0, at[2]).applyAxisAngle(UP, rotation.y).add(position).setY(at[1] + w.car.body.position.y);
        g.alpha = Math.min(0.85, k * 0.42);
        g.size = size * (0.7 + 0.5 * k);
      }
    }
  };
}
const PIPES = pipeMouths('super.glb', 0);
function flames(w: World, k: number) {
  const { z } = w.car.group.position;
  for (const [x, y, pz] of PIPES) {
    w.fx.emit(5 * k, { at: [x, y, pz + z], vel: [0, 0.1, -3.2], jitter: 0.35, spread: 0.015, size: 0.15, grow: 0.2, life: 0.12, color: 0xff8a2a, alpha: 0.8, glow: 1 });
    w.fx.emit(3 * k, { at: [x, y, pz + z], vel: [0, 0.05, -1.8], jitter: 0.15, spread: 0.01, size: 0.11, life: 0.08, color: 0xa9c8ff, alpha: 0.8, glow: 1 });
  }
}
const HOIST = 4.6; // m of chain: its upper end is above any ceiling
/** What the hoist holds, on its chain; `own` puts it away after the scene. */
function hang({ cast, own }: World, load: THREE.Object3D, hook: THREE.Vector3) {
  const rope = chain(HOIST);
  cast.add(rope);
  own.push(rope);
  return (up = 0) => rope.position.copy(load.position).add(hook).setY(load.position.y + hook.y + HOIST + up);
}
/** The spanners on the back wall, ready to rattle. */
function toolBoard(w: World) {
  const [board] = w.set.rattles;
  board.min.set(-3.75, 1.1, -5.975);
  board.max.set(-0.65, 2.5, -5.6);
  return board;
}
/** Where something stands on the bodywork at x, z (car space), and how it leans there. */
function onTop({ car }: World, x: number, z: number) {
  car.group.updateWorldMatrix(true, true);
  const body = car.root!.getObjectByName('body')!;
  const [hit] = new THREE.Raycaster(new THREE.Vector3(x, 3, z), new THREE.Vector3(0, -1, 0)).intersectObject(body, false);
  const at = hit ? car.body.worldToLocal(hit.point.clone()) : new THREE.Vector3(x, 0.85, z);
  const up = hit?.normal?.clone() ?? new THREE.Vector3(0, 1, 0);
  if (up.y < 0) up.negate();
  return { at, tilt: new THREE.Quaternion().setFromUnitVectors(new THREE.Vector3(0, 1, 0), up) };
}
/** A cloud that a falling car presses out from under itself. */
function dustRing(w: World, n: number, power: number, color = DUST) {
  for (let i = 0; i < n; i++) {
    const a = (i / n) * Math.PI * 2 + rnd(-0.1, 0.1);
    const [x, z] = [Math.cos(a), Math.sin(a)];
    w.fx.emit(1, { at: [x * 0.85, 0.06, z * 1.7], vel: [x * power, rnd(0.1, 0.5) * power * 0.35, z * power], jitter: 0.3, size: 0.4, grow: 0.75, life: 2.1, color, alpha: 0.24, drag: 2.1 });
  }
}

// ---------- 1: the shell ----------
const DROP_S = Math.sqrt((2 * 0.46) / 9.81);
const ROLL_S = 1.05;
const LIE_S = 1.3;
const ROAD = [[-0.98, 1.34], [-1.00, 2.15], [-1.62, 2.42]]; // x, z: from the arch towards the camera, in a bow
/** A hubcap off the front wheel's hub: it falls, rolls away and goes round and round until it lies. `s` from the fall. */
function rollAway(cap: THREE.Mesh, s: number) {
  cap.visible = s >= 0;
  if (s < 0) return;
  const k = span(s, DROP_S, DROP_S + ROLL_S);
  const u = k * (1.6 - 0.6 * k); // slower and slower
  const road = (n: 0 | 1) => (1 - u) ** 2 * ROAD[0][n] + 2 * u * (1 - u) * ROAD[1][n] + u * u * ROAD[2][n];
  const way = (n: 0 | 1) => (1 - u) * (ROAD[1][n] - ROAD[0][n]) + u * (ROAD[2][n] - ROAD[1][n]);
  const lie = span(s, DROP_S + ROLL_S, DROP_S + ROLL_S + LIE_S);
  const lean = Math.max(0.02, (1.45 - 0.35 * k) * (1 - lie) ** 1.35); // between its face and the ground
  const turn = Math.atan2(way(0), -way(1)) + 9 * lie + 16 * lie ** 3;
  const drop = Math.min(s, DROP_S);
  cap.position.set(road(0), HUBCAP_R * Math.sin(lean) + 0.46 - 4.905 * drop * drop, road(1));
  const face = new THREE.Vector3(Math.sin(lean) * Math.cos(turn), Math.cos(lean), Math.sin(lean) * Math.sin(turn));
  cap.quaternion.setFromUnitVectors(new THREE.Vector3(0, 1, 0), face);
  cap.rotateY(-u * 1.75 / HUBCAP_R);
}
const BOOM_TIP = 8.6;
const MAGNET_H = 0.98;
const ROOF = 1.262;
const shell: Script = {
  set: 'yard', length: 9, before: (car) => car,
  shots: [
    { from: 0, keys: [[0, -4.6, 0.6, 7.8, 0, 2.7, 0, 42], [3.2, -4.25, 0.55, 6.9, 0, 1.25, 0, 42], [4.4, -3.9, 0.55, 6.0, 0, 0.9, 0, 40], [5.6, -3.6, 0.6, 5.6, 0, 0.85, 0.1, 39]] },
    { from: 5.6, keys: [[5.6, -3.0, 0.5, 4.75, -0.35, 0.5, 0.9, 38], [9, -2.8, 0.62, 4.5, -0.4, 0.46, 0.9, 37]] },
  ],
  tall: [
    { from: 0, keys: [[0, -4.5, 0.6, 7.9, 0, 2.9, 0, 60], [3.2, -4.0, 0.55, 6.6, 0, 1.75, 0, 60], [4.4, -3.5, 0.5, 5.7, 0, 1.5, 0, 59], [5.6, -3.2, 0.5, 5.2, 0, 1.4, 0, 58]] },
    { from: 5.6, keys: [[5.6, -2.7, 0.5, 5.0, 0, 1.05, 0.4, 58], [9, -2.45, 0.6, 4.75, 0, 1.0, 0.35, 58]] },
  ],
  run(w, d) {
    const [magnet, cable] = [w.set.node('magnet'), w.set.node('cable')];
    const stop = ROOF + STAND_LIFT + 0.42;
    const [GO, HIT] = [3.45, 3.45 + Math.sqrt((2 * 0.42) / 9.81)];
    const cap = hubcap();
    w.cast.add(cap);
    w.own.push(cap);
    const FALL = 5.95;
    return {
      cues: [
        [0.2, () => d.sound('gulls')], [0.1, () => d.sound('crane')], [1.3, () => d.sound('chain')], [GO, () => d.sound('letGo')],
        [HIT, () => {
          d.sound('drop');
          d.jolt(1);
          dustRing(w, 44, 2.6);
          for (const x of [-1, 1]) w.fx.emit(16, { at: [x * 0.9, 0.45, 0], spread: 1.1, vel: [x * 1.1, 1.2, 0], jitter: 0.9, size: 0.035, life: 1.1, color: 0x6a3a1e, alpha: 1, gravity: 9, floor: true });
        }],
        [HIT + 0.55, () => d.sound('groan')],
        [HIT + 0.9, () => w.fx.emit(10, { at: [0, 0.35, 0.6], spread: 0.8, size: 0.03, life: 0.9, color: 0x6a3a1e, alpha: 1, gravity: 6 })],
        // Silence, and then something that had been holding on lets go too.
        [FALL - 0.05, () => d.sound('tink')],
        [FALL + DROP_S, () => {
          d.sound('hubcap');
          w.fx.emit(5, { at: [-0.98, 0.04, 1.34], jitter: 0.4, size: 0.14, grow: 0.4, life: 0.7, color: DUST, alpha: 0.25, drag: 2 });
        }],
      ],
      frame(t) {
        rollAway(cap, t - FALL);
        const held = t < GO;
        const y = held ? lerp(4.9, stop, out(span(t, 0, 3.2))) : lerp(stop, 4.6, smooth(span(t, GO + 0.25, GO + 3.4)));
        const swing = held ? 0.055 * Math.cos(t * 1.9) * (1 - span(t, 0, 3.4) * 0.75) : 0.07 * Math.sin((t - GO) * 2.4) * Math.exp(-(t - GO) * 0.35);
        const L = BOOM_TIP - y;
        magnet.position.set(Math.sin(swing) * L, BOOM_TIP - Math.cos(swing) * L, 0);
        magnet.rotation.z = swing;
        const link = L - MAGNET_H;
        cable.position.set(Math.sin(swing) * link, BOOM_TIP - Math.cos(swing) * link, 0);
        cable.rotation.z = swing;
        cable.scale.y = link;
        const { body } = w.car;
        if (held) {
          body.position.set(magnet.position.x - Math.sin(swing) * -ROOF, magnet.position.y - Math.cos(swing) * ROOF, 0);
          body.rotation.set(0.02 * Math.sin(t * 1.4), 0.75 * (1 - smooth(span(t, 0, 3.3))), swing);
          if (Math.random() < 0.25) w.fx.emit(1, { at: [rnd(-0.8, 0.8), body.position.y + 0.15, rnd(-1.9, 1.9)], size: 0.022, life: 0.8, color: 0x6a3a1e, alpha: 1, gravity: 7 });
          return;
        }
        const fall = Math.min(t, HIT) - GO;
        const after = t - HIT;
        body.position.set(0, STAND_LIFT + 0.42 - 4.905 * fall * fall + Math.abs(spring(after, 22, 7)) * 0.05, 0);
        body.rotation.set(spring(after, 17, 5) * 0.012, 0, spring(after, 13, 4.4) * 0.016);
      },
    };
  },
};

// ---------- 2: the wheels ----------
const wheels: Script = {
  set: 'shop', length: 8.6, before: (car) => ({ ...car, done: 1 }),
  shots: [
    { from: 0, keys: [[0, 2.7, 0.44, 4.3, 0.15, 0.62, 0.3, 40], [4.9, 3.05, 0.5, 3.55, 0.15, 0.58, 0, 41]] },
    { from: 4.9, keys: [[4.9, 3.2, 0.4, 3.8, 0, 0.5, 0.1, 40], [6.2, 3.2, 0.42, 3.8, 0, 0.5, 0.1, 40], [8.6, 2.6, 1.0, 4.1, 0, 0.58, 0, 41]] },
  ],
  tall: [
    { from: 0, keys: [[0, 2.9, 0.55, 5.5, 0.3, 0.85, 0.5, 60], [4.9, 3.25, 0.6, 5.0, 0.3, 0.82, 0.45, 60]] },
    { from: 4.9, keys: [[4.9, 3.3, 0.5, 4.6, 0, 0.6, 0.1, 60], [6.2, 3.3, 0.52, 4.6, 0, 0.6, 0.1, 60], [8.6, 2.75, 1.1, 4.7, 0, 0.7, 0, 61]] },
  ],
  run(w, d) {
    const { car } = w;
    const homes = homesOf(w);
    const ROLL = 0.95;
    const HOP = 0.3;
    const at = [2.35, 0.35, 3.3, 1.15]; // FL FR RL RR: the far side first
    const CLEAR = 1.36; // m from the middle: the lane beside the car
    const stacks = car.group.getObjectByName(STACKS)!.children;
    const [PULL, DROP] = [5.35, 5.62];
    const HIT = DROP + Math.sqrt((2 * STAND_LIFT) / 9.81);
    return {
      cues: [
        ...at.flatMap((from, i): [number, () => void][] => [
          [from, () => {
            car.wheels[i].pivot.visible = true;
            d.sound('roll');
          }],
          [from + ROLL, () => w.fx.emit(4, { at: [Math.sign(homes[i].x) * CLEAR, 0.05, homes[i].z], jitter: 0.5, size: 0.16, grow: 0.4, life: 0.6, color: DUST, alpha: 0.25, drag: 2 })],
          [from + ROLL + HOP, () => {
            d.sound('hop');
            d.jolt(0.12);
          }],
          [from + ROLL + HOP + 0.06, () => d.sound('gun')],
        ]),
        [PULL, () => d.sound('scrape')],
        [HIT, () => {
          d.sound('settle');
          d.jolt(0.7);
          dustRing(w, 30, 1.9, 0xb7a58e);
        }],
      ],
      frame(t) {
        const fall = Math.max(0, Math.min(t, HIT) - DROP);
        const after = t - HIT;
        const y = STAND_LIFT - 4.905 * fall * fall;
        if (after < 0) {
          car.body.position.y = y;
          car.body.rotation.set(0, 0, 0);
        } else settle(w, homes, spring(after, 13, 3.6) * -0.052, spring(after, 11, 3.4) * 0.010, spring(after, 9, 3.2) * 0.007);
        homes.forEach((home, i) => {
          const { pivot, spin } = car.wheels[i];
          const s = t - at[i];
          if (s < 0) return void (pivot.visible = false);
          if (s > ROLL + HOP + 0.6) {
            if (after < 0) pivot.position.copy(home);
            return;
          }
          const side = Math.sign(home.x);
          const lane = side * CLEAR;
          const go = out(span(s, 0, ROLL));
          const hop = span(s, ROLL, ROLL + HOP);
          const x = lerp(lane, home.x, hop * hop);
          const z = lerp(5.6, home.z, go);
          const up = lerp(-STAND_LIFT, 0, smooth(hop)) + Math.sin(hop * Math.PI) * 0.2;
          // Turned tight by the wrench: a rattle that spins it on.
          const gun = span(s, ROLL + HOP + 0.05, ROLL + HOP + 0.5);
          const buzz = gun > 0 && gun < 1 ? Math.sin(s * 190) * 0.004 : 0;
          pivot.position.set(x + buzz, home.y + up + buzz, z);
          pivot.rotation.z = -side * Math.sin(hop * Math.PI) * 0.35;
          spin.rotation.x = (z - home.z) / home.y - out(gun) * 5.2;
        });
        stacks.forEach((stack, i) => {
          const side = i % 2 ? -1 : 1;
          const k = out(span(t, PULL + i * 0.02, PULL + 0.75));
          stack.position.x = side * (STAND.x + k * 1.55);
          stack.rotation.y = side * k * (i > 1 ? -0.7 : 0.5);
        });
      },
    };
  },
};

// ---------- 3: the engine ----------
const engine: Script = {
  set: 'shop', length: 11, before: (car) => ({ ...car, done: 2 }),
  shots: [
    { from: 0, keys: [[0, -2.25, 1.85, -3.35, 0, 1.4, -1.15, 42], [2.8, -1.95, 1.72, -3.05, 0, 1.0, -1.15, 40]] },
    { from: 2.8, keys: [[2.8, -2.9, 0.75, -4.3, -0.2, 0.6, -1.0, 42], [6.5, -2.4, 0.65, -4.6, -0.1, 0.55, -1.3, 40]] },
    { from: 6.5, keys: [[6.5, 1.9, 0.6, 5.0, 0, 0.62, 0.4, 36], [8.4, 1.75, 0.58, 4.6, 0, 0.62, 0.4, 36]] },
    { from: 8.4, keys: [[8.4, 0.95, 1.4, -2.95, -1.95, 1.62, -5.9, 42], [9.4, 0.75, 1.42, -3.15, -1.95, 1.65, -5.9, 42]] },
    { from: 9.4, keys: [[9.4, -2.7, 0.7, 4.3, 0.1, 0.6, 0, 41], [11, -2.45, 0.8, 4.0, 0.1, 0.6, 0, 41]] },
  ],
  tall: [
    { from: 0, keys: [[0, -2.1, 1.95, -3.75, 0, 1.4, -1.15, 58], [2.8, -1.85, 1.85, -3.5, 0, 1.05, -1.15, 56]] },
    { from: 2.8, keys: [[2.8, -2.6, 1.0, -4.85, 0.1, 0.7, -1.1, 64], [6.5, -2.1, 0.9, -4.95, 0.1, 0.65, -1.3, 62]] },
    { from: 6.5, keys: [[6.5, 1.9, 0.75, 5.5, 0, 0.75, 0.3, 58], [8.4, 1.75, 0.7, 5.2, 0, 0.75, 0.3, 58]] },
    { from: 8.4, keys: [[8.4, 0.3, 1.5, -2.6, -2.05, 1.6, -5.9, 58], [9.4, 0.15, 1.5, -2.8, -2.05, 1.62, -5.9, 58]] },
    { from: 9.4, keys: [[9.4, -2.8, 0.85, 4.8, 0.1, 0.75, 0, 60], [11, -2.6, 0.95, 4.5, 0.1, 0.75, 0, 60]] },
  ],
  run(w, d) {
    const homes = homesOf(w);
    const lamps = lampsOf(w);
    const [IN, SHUT, CATCH] = [2.0, 2.8, 6.6];
    let voice: EngineVoice | null = null;
    const board = toolBoard(w);
    // Down into the car first: the cover is off, and back on with the cut to the key.
    const block = vEight();
    block.scale.setScalar(0.84);
    const well = engineBay(BAY, (z) => 1.275 + z * 0.19, 0.22);
    openBay(w.car, true);
    w.cast.add(block, well);
    w.own.push(block, well);
    const rope = hang(w, block, new THREE.Vector3(0, ENGINE_HOOK * 0.84, 0));
    const cough = (n: number) => {
      for (const [x, y, z] of PIPES) {
        w.fx.emit(n, { at: [x, y, z], vel: [0, 0.4, -2], jitter: 0.8, size: 0.018, life: 0.5, color: 0xffb060, alpha: 1, glow: 1, streak: 0.03, gravity: 5 });
      }
    };
    const [COUGH, BANG] = [4.2, 5.7];
    const starts = [[3.3, COUGH], [4.75, BANG], [6.15, CATCH]];
    const revs = (t: number) => 0.12 + 0.85 * smooth(span(t, CATCH, CATCH + 0.35)) * (1 - 0.75 * smooth(span(t, CATCH + 0.6, CATCH + 1.3))) + 0.8 * smooth(span(t, 8.4, 8.75)) * (1 - smooth(span(t, 9.1, 9.8)));
    return {
      cues: [
        [0.05, () => d.sound('chain')], [0.8, () => d.sound('chain')],
        [IN, () => {
          d.sound('clunk');
          d.jolt(0.75);
          dustRing(w, 18, 1.1, 0xb7a58e);
          w.fx.emit(14, { at: [0, 1.0, -1.2], spread: 0.35, vel: [0, 0.9, 0], jitter: 0.9, size: 0.022, life: 0.9, color: 0x6a3a1e, alpha: 1, gravity: 7 });
        }],
        [SHUT, () => {
          d.sound('lid');
          openBay(w.car, false);
          block.visible = well.visible = false;
        }],
        [3.0, () => d.sound('click')],
        ...starts.map(([a]): [number, () => void] => [a, () => d.sound('starter')]),
        [COUGH, () => {
          d.sound('cough');
          cough(5);
        }],
        [BANG, () => {
          d.sound('bang');
          d.jolt(0.35);
          cough(12);
        }],
        [CATCH, () => {
          voice = d.engine();
          d.sound('bang');
          d.jolt(0.4);
          w.car.build.uniforms.buildLamps.value.z = 1;
        }],
        [CATCH + 0.45, () => d.sound('shake')],
        [8.45, () => d.sound('rattle')],
        [9.25, () => d.sound('bang')],
        [10.3, () => voice?.stop(0.9)],
      ],
      frame(t) {
        if (t < SHUT) {
          const come = smooth(span(t, 0, 1.75));
          const last = span(t, 1.8, IN) ** 2;
          const sway = 0.09 * Math.cos(t * 3.1) * (1 - come);
          block.position.set(sway, 0.41 + lerp(1.15, 0.10, come) * (1 - last), -1.2 + sway * 0.6);
          block.rotation.set(0, Math.PI + sway * 2.2, sway * 0.5);
        }
        rope(t < SHUT ? smooth(span(t, IN + 0.35, SHUT)) * 0.9 : HOIST);
        const cranking = starts.some(([a, b]) => t > a && t < b);
        const on = t > CATCH;
        const r = on ? revs(t) : 0;
        if (cranking) settle(w, homes, Math.sin(t * 40) * 0.0016, 0, Math.sin(t * 20) * 0.0035);
        else {
          const kick = spring(t - COUGH, 24, 6) * 0.006 + spring(t - BANG, 22, 5) * 0.012 + spring(t - CATCH, 15, 3.4) * 0.024;
          const weight = spring(t - IN, 13, 3.6);
          settle(w, homes, on ? Math.sin(t * 61) * 0.0011 * (0.6 + r) : weight * -0.045, weight * -0.016, kick + (on ? Math.sin(t * 47) * 0.0016 * (0.5 + r) : 0));
        }
        voice?.rev(r, 1.5);
        // The lamps try too, and give up.
        const flicker = cranking ? 0.10 + 0.08 * Math.sin(t * 33) : 0;
        lamps(on ? 0.6 + 1.5 * Math.exp(-(t - CATCH) * 2.6) * (0.8 + 0.2 * Math.sin(t * 50)) : flicker, on ? 0.55 + 0.6 * Math.exp(-(t - CATCH) * 3) : flicker);
        // What it coughs up comes in a gush, not in one ball.
        for (const [from, long, n] of [[COUGH, 0.28, 0.9], [BANG, 0.5, 1.5]]) {
          const k = (t - from) / long;
          if (k > 0 && k < 1) for (const [x, y, z] of PIPES) w.fx.emit(n * (1.2 - k), { at: [x, y, z - 0.05], vel: [0, 0.2, -2.6 * (1.2 - k)], jitter: 0.55, size: 0.14, grow: 0.95, life: 2.3, color: k < 0.4 ? 0x4c4844 : SMOKE, alpha: 0.42, drag: 1.7, gravity: -0.35 });
        }
        if ((t > CATCH + 0.02 && t < CATCH + 0.4) || (t > 8.85 && t < 9.4)) flames(w, 1);
        if (on && Math.random() < 0.3) w.fx.emit(1, { at: [...PIPES[Math.random() < 0.5 ? 0 : 1]], vel: [0, 0.2, -0.9], jitter: 0.2, size: 0.14, grow: 0.6, life: 1.4, color: 0x8b857e, alpha: 0.13, drag: 1.2 });
        board.amount = on ? 0.0045 * smooth(clamp((r - 0.25) * 2)) : 0;
      },
    };
  },
};

// ---------- 4: the paint ----------
const paint: Script = {
  set: 'shop', length: 9.8, before: (car) => ({ ...car, done: 3 }),
  shots: [
    { from: 0, keys: [[0, 3.1, 1.15, 4.3, 0, 0.42, 0, 42], [1.2, 3.0, 1.1, 4.15, 0, 0.42, 0, 42]] },
    { from: 1.2, keys: [[1.2, 3.75, 0.95, -2.2, 0, 0.6, -1.0, 42], [3.1, 3.95, 0.95, 0.4, 0, 0.6, -0.1, 42], [5.0, 3.5, 0.95, 2.9, 0, 0.6, 0.5, 42]] },
    { from: 5.0, keys: [[5.0, 3.0, 0.62, 3.6, 0, 0.58, 0.1, 40], [9.8, 3.25, 1.0, 3.2, 0, 0.6, -0.05, 40]] },
  ],
  tall: [
    { from: 0, keys: [[0, 3.1, 1.3, 5.2, 0, 0.75, 0, 60], [1.2, 3.0, 1.25, 5.05, 0, 0.75, 0, 60]] },
    { from: 1.2, keys: [[1.2, 3.9, 1.1, -2.6, 0, 0.7, -0.9, 64], [3.1, 4.1, 1.1, 0.3, 0, 0.7, -0.1, 66], [5.0, 3.7, 1.1, 3.4, 0, 0.7, 0.4, 64]] },
    { from: 5.0, keys: [[5.0, 3.1, 0.8, 4.4, 0, 0.7, 0.1, 58], [9.8, 3.3, 1.15, 4.0, 0, 0.72, 0, 58]] },
  ],
  run(w, d) {
    const { car } = w;
    const lamps = lampsOf(w);
    const gun = propMesh('spray')!;
    gun.scale.setScalar(1.25);
    gun.visible = false;
    w.cast.add(gun);
    const [FROM, TO] = [1.5, 4.7];
    const want = new THREE.Color();
    let shown = 0; // how much of the wish is to be seen: picking happens in half-light
    const imagine = (k: number) => {
      w.set.dim(new THREE.Color(1, 1, 1).lerp(new THREE.Color(0.30, 0.33, 0.42), k), 1);
      w.room(1 - 0.55 * k);
    };
    return {
      hold: 0.9,
      cues: [
        [0.95, () => {
          car.paint.color.set(d.color());
          d.sound('click');
        }],
        [FROM - 0.15, () => {
          gun.visible = true;
          d.sound('spray');
        }],
        [TO + 0.1, () => (gun.visible = false)],
        [6.1, () => d.sound('shine')],
      ],
      idle(dt) {
        shown = Math.min(1, shown + dt * 2.2);
        want.set(d.color());
        car.paint.color.lerp(want, 1 - Math.exp(-dt * 11));
        setPaintEdge(car, 1);
        setNoseEdge(car, 1); // the whole car, as it is going to be
        imagine(smooth(shown));
        lamps(0.35, 0.4);
      },
      frame(t, dt) {
        const k = span(t, FROM, TO);
        if (t < 0.9) imagine(0);
        else {
          setNoseEdge(car, 0);
          shown = Math.max(0, shown - dt * 6);
          imagine(smooth(shown));
        }
        setPaintEdge(car, t < FROM ? 0 : k);
        setWet(car, t < FROM ? 0 : 1 - smooth(span(t, 6.5, 9.4)) * 0.8);
        lamps(0.5, 0.5);
        setSweep(car, lerp(-2.4, 2.6, span(t, 6.0, 8.6)), Math.sin(Math.PI * span(t, 6.0, 8.6)));
        if (!gun.visible) return;
        const edge = -2.75 + 5.5 * k;
        const wave = Math.sin(t * 7.5);
        const from = new THREE.Vector3(1.85, 0.72 + wave * 0.32, edge + 0.12);
        gun.position.copy(from);
        gun.rotation.set(wave * 0.22, -Math.PI / 2 - 0.12, 0);
        if (k <= 0 || k >= 1) return;
        const c = new THREE.Color(d.color()).lerp(new THREE.Color(0xffffff), 0.07).getHex();
        w.fx.emit(2.6, { at: [from.x - 0.05, from.y, from.z], vel: [-3.6, -wave * 0.8, 0], jitter: 0.35, size: 0.08, grow: 1.7, life: 0.45, color: c, alpha: 0.42, drag: 2.5 });
        w.fx.emit(1.3, { at: [0.98, from.y, edge], vel: [0.35, 0.25, 0.5], jitter: 0.4, spread: 0.22, size: 0.36, grow: 0.8, life: 1.6, color: c, alpha: 0.16, drag: 1.2 });
        w.fx.emit(0.8, { at: [rnd(-0.8, 0.8), 1.1, edge], vel: [0, 0.35, 0.4], jitter: 0.3, size: 0.4, grow: 0.7, life: 1.5, color: c, alpha: 0.08, drag: 1.2 });
      },
    };
  },
};

// ---------- 5: the ram ----------
const bumper: Script = {
  set: 'shop', length: 9.2, before: (car) => ({ ...car, done: 4 }),
  shots: [
    { from: 0, keys: [[0, 2.3, 1.0, 5.7, 0.35, 0.85, 2.2, 42], [1.4, 1.95, 0.85, 5.1, 0.1, 0.62, 2.2, 40], [2.5, 1.5, 0.7, 4.5, 0, 0.5, 2.2, 38]] },
    { from: 2.5, keys: [[2.5, -1.35, 0.24, 3.75, 0, 0.5, 2.2, 40], [4.6, -1.5, 0.26, 3.9, 0, 0.5, 2.0, 40]] },
    { from: 4.6, keys: [[4.6, 1.8, 0.75, 4.5, 0, 0.55, 1.5, 38], [6.7, 2.0, 0.8, 4.6, 0, 0.55, 1.4, 38]] },
    { from: 6.7, keys: [[6.7, 3.6, 0.7, 3.55, 0, 0.6, 2.35, 48], [8.0, 3.6, 0.7, 3.55, 0, 0.62, 2.5, 48], [9.2, 3.2, 0.68, 4.3, 0, 0.57, 2.1, 45]] },
  ],
  tall: [
    { from: 0, keys: [[0, 2.1, 1.1, 5.7, 0.35, 1.0, 2.1, 60], [1.4, 1.8, 1.0, 5.2, 0.1, 0.75, 2.1, 58], [2.5, 1.45, 0.85, 4.8, 0, 0.6, 2.1, 56]] },
    { from: 2.5, keys: [[2.5, -2.5, 0.5, 4.4, 0, 0.7, 1.5, 58], [4.6, -2.65, 0.55, 4.45, 0, 0.7, 1.4, 58]] },
    { from: 4.6, keys: [[4.6, 1.8, 0.9, 5.0, 0, 0.65, 1.4, 56], [6.7, 2.0, 0.95, 5.1, 0, 0.65, 1.3, 56]] },
    { from: 6.7, keys: [[6.7, 3.7, 0.95, 4.0, 0, 0.75, 2.4, 68], [8.0, 3.7, 0.95, 4.0, 0, 0.8, 2.6, 68], [9.2, 3.3, 0.92, 4.7, 0, 0.74, 2.2, 64]] },
  ],
  run(w, d) {
    const { car } = w;
    const homes = homesOf(w);
    const lamps = lampsOf(w);
    const ram = ramMesh(car.file!, true)!;
    const seat = ram.position.clone();
    w.cast.add(ram);
    const rope = hang(w, ram, new THREE.Vector3(0, 0.16, 0.02));
    const drum = oilDrum();
    drum.visible = false;
    w.cast.add(drum);
    w.own.push(drum);
    const [HIT, WELD, GO] = [2.3, [2.75, 4.35], 7.35];
    const RUSH = 0.42;
    let voice: EngineVoice | null = null;
    const flash = { rim: w.lights.rim.intensity, color: w.lights.rim.color.clone(), at: w.lights.rim.position.clone() };
    let sparkAt = 0;
    return {
      cues: [
        [0.1, () => d.sound('chain')], [1.2, () => d.sound('chain')],
        [HIT, () => {
          d.sound('mount');
          d.jolt(0.5);
          w.fx.emit(14, { at: [0, 0.4, 2.3], vel: [0, 0.8, 1.2], jitter: 1.4, size: 0.018, life: 0.5, color: 0xffc070, alpha: 1, glow: 1, gravity: 7, streak: 0.03 });
        }],
        [WELD[0], () => d.sound('weld')], [WELD[0] + 0.75, () => d.sound('weld')], [WELD[0] + 1.25, () => d.sound('weld')],
        [4.65, () => d.sound('spray')],
        [6.75, () => {
          drum.visible = true;
          voice = d.engine();
        }],
        [GO, () => d.sound('squeal')],
        [GO + RUSH, () => {
          d.sound('drum');
          d.jolt(0.8);
          w.fx.emit(16, { at: [0, 0.4, 3.35], vel: [0, 1, 3], jitter: 1.6, size: 0.02, life: 0.5, color: 0xffc070, alpha: 1, glow: 1, gravity: 7, streak: 0.03 });
        }],
        [8.4, () => voice?.stop(0.8)],
      ],
      frame(t, dt) {
        // In on the hoist, and pressed home.
        const come = smooth(span(t, 0, 1.75));
        const push = span(t, 1.95, HIT);
        const sway = 0.16 * Math.cos(t * 2.6) * (1 - come * 0.85) * (1 - push);
        if (t < HIT + 0.05) {
          ram.position.set(lerp(1.5, 0, come) + sway * 0.5, seat.y + lerp(0.95, 0.03, come) * (1 - push), seat.z + lerp(1.0, 0.42, come) * (1 - push * push));
          ram.rotation.set(0, sway * 1.6, sway * 0.4);
        } else {
          ram.position.set(seat.x, seat.y, seat.z + car.group.position.z);
          ram.rotation.set(0, 0, 0);
        }
        rope(smooth(span(t, HIT + 0.05, 2.7)) * 4.2); // out of the room
        // The weld lights the nose from below, a different white every time.
        const welding = t > WELD[0] && t < WELD[1] && Math.sin(t * 4.1) > -0.75;
        const { rim } = w.lights;
        sparkAt -= dt;
        if (welding && sparkAt <= 0) {
          sparkAt = rnd(0.03, 0.09);
          const x = Math.sin(t * 4.1) > 0.2 ? 0.42 : -0.42;
          rim.color.setHex(0xbfd8ff);
          rim.intensity = rnd(2, 9);
          rim.position.set(x * 4, 1.5, 9);
          w.fx.glows.length = 4;
          w.fx.glows.push({ at: new THREE.Vector3(x, seat.y, seat.z + 0.03), size: rnd(0.7, 1.7), color: 0xcfe2ff, alpha: rnd(0.55, 1) });
          w.fx.emit(9, { at: [x, seat.y, seat.z + 0.03], vel: [0, 1.0, 1.1], jitter: 1.9, size: 0.014, life: 0.75, color: 0xffd9a0, alpha: 1, glow: 1, gravity: 8, streak: 0.035, floor: true });
          w.fx.emit(0.5, { at: [x, seat.y + 0.1, seat.z + 0.05], vel: [0, 0.6, 0.1], size: 0.2, grow: 0.5, life: 1.6, color: 0x9aa0a8, alpha: 0.16 });
        } else if (!welding && w.fx.glows.length > 4) {
          w.fx.glows.length = 4;
          rim.intensity = flash.rim;
          rim.color.copy(flash.color);
          rim.position.copy(flash.at);
        }
        w.set.dim(0xffffff, welding ? 0.66 + rim.intensity * 0.035 : 1);
        // The nose gets its paint.
        const wet = span(t, 4.7, 6.1);
        setNoseEdge(car, wet);
        setWet(car, wet > 0 ? 1 - span(t, 7, 9) * 0.8 : 0);
        if (wet > 0 && wet < 1) {
          const x = -1.2 + 2.4 * wet;
          const c = new THREE.Color(d.color()).lerp(new THREE.Color(0xffffff), 0.07).getHex();
          w.fx.emit(1.8, { at: [x, 0.42, 2.35], vel: [0.4, 0.3, 0.5], jitter: 0.4, spread: 0.16, size: 0.28, grow: 0.9, life: 1.1, color: c, alpha: 0.13, drag: 1.4 });
        }
        // Tried out on the first thing in the way.
        const s = t - GO;
        const rush = clamp(s / RUSH);
        const z = s < 0 ? 0 : rush < 1 ? 0.86 * rush * rush : 0.86 + 0.24 * out(span(s, RUSH, RUSH + 0.4));
        car.group.position.z = z;
        for (const { spin } of car.wheels) spin.rotation.x = z / 0.385;
        settle(w, homes, 0, s > 0 ? -0.014 * Math.sin(Math.PI * clamp(s / RUSH)) + spring(s - RUSH, 10, 3.2) * 0.022 : 0);
        voice?.rev(s < 0 ? 0.1 + 0.45 * smooth(span(t, 6.9, 7.3)) : 0.9 * (1 - smooth(span(s, RUSH, RUSH + 0.9))) + 0.08, 1.3);
        lamps(0.5, s > RUSH ? 0.9 : 0.5);
        const f = s - RUSH;
        if (f < 0) drum.position.set(0.05, 0, 3.75);
        else {
          drum.position.set(0.05 - f * 1.2, 0.05 + 4.4 * f - 4.9 * f * f * 0.62, 3.75 + f * 6.5);
          drum.rotation.set(f * 9, f * 2, f * 3);
          drum.visible = f < 1.1;
        }
      },
    };
  },
};

// ---------- 6: the ferry horn ----------
const extras: Script = {
  set: 'shop', length: 9.2, before: (car) => ({ ...car, done: 5 }),
  shots: [
    { from: 0, keys: [[0, 2.0, 1.85, 2.6, 0, 1.25, -0.1, 40], [1.5, 1.75, 1.75, 2.2, 0, 1.2, -0.1, 38], [3.0, 1.35, 1.62, 1.8, 0, 1.25, -0.05, 36]] },
    { from: 3.0, keys: [[3.0, 2.5, 0.75, 4.7, 0, 0.95, 0, 42], [4.25, 2.45, 0.75, 4.6, 0, 0.95, 0, 42]] },
    { from: 4.25, keys: [[4.25, -0.32, 1.18, 3.25, 0.14, 1.03, 0.8, 28], [5.25, -0.28, 1.16, 3.1, 0.14, 1.03, 0.8, 27]] },
    { from: 5.25, keys: [[5.25, -3.1, 1.25, 4.0, 0, 0.85, 0, 43], [9.2, -2.3, 1.05, 4.4, 0.1, 0.8, 0, 42]] },
  ],
  tall: [
    { from: 0, keys: [[0, 2.0, 1.95, 2.9, 0, 1.3, -0.1, 58], [1.5, 1.75, 1.85, 2.5, 0, 1.25, -0.1, 56], [3.0, 1.4, 1.75, 2.1, 0, 1.25, -0.05, 52]] },
    { from: 3.0, keys: [[3.0, 2.5, 0.9, 5.2, -0.1, 1.05, 0.35, 61], [4.25, 2.45, 0.9, 5.1, -0.1, 1.05, 0.35, 61]] },
    { from: 4.25, keys: [[4.25, 1.25, 1.4, 3.65, 0.15, 1.15, 0.6, 48], [5.25, 1.18, 1.37, 3.5, 0.15, 1.15, 0.6, 47]] },
    { from: 5.25, keys: [[5.25, -3.1, 1.35, 4.7, 0, 0.95, 0, 62], [9.2, -2.4, 1.15, 4.9, 0.05, 0.9, 0, 60]] },
  ],
  run(w, d) {
    const homes = homesOf(w);
    const lamps = lampsOf(w);
    const horn = propMesh('ferry_horn')!;
    const roof = socketOf(w.car, 'roof');
    const foot = roof.position.y;
    w.car.body.add(horn);
    const [ON, BLOW, END] = [1.5, 3.3, 5.25];
    const board = toolBoard(w);
    // Usta has put his tea down on the bonnet. He would.
    const tea = teaGlass();
    w.own.push(tea.root);
    w.loose.push(tea.material);
    const spot = onTop(w, 0.34, 1.32);
    const slide = new THREE.Vector3(-0.09, 0, 0.05);
    w.car.body.add(tea.root);
    return {
      cues: [
        [ON, () => {
          d.sound('hop');
          d.jolt(0.2);
        }],
        [1.75, () => d.sound('ratchet')], [2.4, () => d.sound('ratchet')],
        [BLOW, () => {
          d.horn();
          d.jolt(0.9);
          w.fx.emit(20, { at: [0, foot + 0.15, 0.35], vel: [0, 0.2, 4.5], jitter: 0.9, size: 0.2, grow: 1.6, life: 0.7, color: 0xf2ece0, alpha: 0.24, drag: 2.4 });
          // Years of dust off the beams, and the invoices.
          w.fx.emit(70, { at: [0, 4.0, 0.6], spread: 0.15, vel: [0, -0.8, 0], jitter: 2.0, size: 0.16, grow: 0.28, life: 2.8, color: 0xd6c4a6, alpha: 0.22, gravity: 0.5, drag: 0.9 });
          w.fx.emit(24, { at: [2.4, 1.5, -0.5], spread: 0.7, vel: [-1.4, 2.2, 0.8], jitter: 1.1, size: 0.18, life: 3.6, color: 0xddd3ba, alpha: 1, gravity: 1.5, drag: 1.3, flat: true, floor: true });
        }],
        [BLOW + 0.15, () => d.sound('glasses')], [BLOW + 1.5, () => d.sound('glasses')], [BLOW + 0.9, () => d.sound('flutter')], [BLOW + 0.4, () => d.sound('rattle')],
        [5.9, () => {
          d.phone(true);
          d.sound('pop');
        }],
      ],
      frame(t) {
        const come = out(span(t, 0.1, 1.2));
        const land = span(t, 1.28, ON);
        horn.position.set(0, foot + lerp(1.5, 0.28, come) * (1 - land * land), roof.position.z);
        horn.rotation.y = (1 - come) * 2.4 + (t > 1.75 && t < 2.9 ? Math.sin(t * 44) * 0.012 : 0);
        const blow = smooth(span(t, BLOW, BLOW + 0.1)) * (1 - smooth(span(t, END, END + 0.7)));
        settle(w, homes, blow * Math.sin(t * 63) * 0.0032 - spring(t - ON, 15, 6) * 0.02, blow * 0.006, blow * Math.sin(t * 41) * 0.0028);
        board.amount = blow * 0.0045;
        const walked = smooth(span(t, BLOW + 0.1, END + 0.2));
        tea.root.position.copy(spot.at).addScaledVector(slide, walked);
        tea.root.position.y += blow * Math.abs(Math.sin(t * 57)) * 0.0022;
        tea.root.quaternion.copy(spot.tilt);
        tea.root.rotateY(walked * 0.7 + blow * Math.sin(t * 39) * 0.02);
        tea.glass.position.set(blow * Math.sin(t * 83) * 0.0012, blow * Math.abs(Math.sin(t * 71)) * 0.0025, blow * Math.cos(t * 67) * 0.0012);
        tea.sugar.position.y = blow * Math.abs(Math.sin(t * 44)) * 0.008;
        lamps(0.5 + blow * 0.25, 0.5);
        if (blow > 0.4 && Math.random() < 0.5) w.fx.emit(2, { at: [rnd(-2.5, 2.5), 4.0, rnd(-3, 4)], vel: [0, -0.7, 0], jitter: 0.25, size: 0.12, grow: 0.25, life: 2.4, color: 0xd6c4a6, alpha: 0.2, gravity: 0.6, drag: 0.8 });
      },
    };
  },
};

// ---------- 7: the key ----------
const DOOR_H = 3.3;
// Out of the door and right, down the street, clear of the car parked on the left and the shops across: the rear axle runs
// straight to `at` (m, z) and then round a bend of radius `r`.
const BEND = { at: 6.45, r: 5.2 };
const BEND_SPEED = 8; // m/s
/** The car `way` metres from where it stands; `slide` (rad) is how far its tail hangs out. Returns how far round it is, 0..1. */
function driveOff({ car: { group } }: World, axle: number, way: number, slide: number): number {
  const past = Math.max(0, axle + way - BEND.at);
  const turn = Math.min(past / BEND.r, Math.PI / 2);
  const on = past - turn * BEND.r;
  const yaw = turn + slide * Math.sin(2 * turn);
  group.rotation.y = -yaw;
  group.position.set(BEND.r * (Math.cos(turn) - 1) - on + axle * Math.sin(yaw), 0, Math.min(axle + way, BEND.at) + BEND.r * Math.sin(turn) - axle * Math.cos(yaw));
  return turn / (Math.PI / 2);
}
const key: Script = {
  set: 'shop', length: 11.5, before: (car) => car,
  shots: [
    { from: 0, keys: [[0, 1.5, 0.95, 4.75, -0.05, 0.85, 0.6, 36], [1.6, 1.45, 0.92, 4.6, -0.05, 0.82, 0.6, 36]] },
    { from: 1.6, keys: [[1.6, 2.95, 0.6, 4.35, 0, 0.62, 0.1, 40], [4.5, 2.45, 0.7, 4.3, 0, 0.62, 0.1, 40]] },
    { from: 4.5, keys: [[4.5, -2.7, 0.75, 4.0, 0, 0.6, 0.3, 42], [7.4, -3.3, 0.95, 1.7, 0, 0.6, -0.1, 44]] },
    { from: 7.4, keys: [[7.4, -1.5, 1.15, -5.0, 0.15, 1.0, 1.4, 44], [8.5, -1.35, 1.1, -4.9, 0.15, 1.0, 1.7, 44], [10, -0.3, 1.2, -2.3, 0, 1.0, 5.6, 44], [11.1, 0.7, 1.3, 0.6, -1.6, 1.0, 9.6, 46], [11.9, 0.95, 1.32, 1.4, -3.0, 1.0, 11, 46]] },
  ],
  tall: [
    { from: 0, keys: [[0, 1.5, 1.05, 5.1, -0.05, 0.9, 0.6, 56], [1.6, 1.45, 1.0, 4.95, -0.05, 0.88, 0.6, 56]] },
    { from: 1.6, keys: [[1.6, 3.0, 0.75, 5.0, -0.1, 0.75, 0.5, 61], [4.5, 2.55, 0.85, 4.9, -0.1, 0.75, 0.5, 61]] },
    { from: 4.5, keys: [[4.5, -2.5, 0.9, 4.9, 0, 0.8, 0.4, 60], [7.4, -3.3, 1.05, 4.2, 0.2, 0.78, 0.45, 64]] },
    { from: 7.4, keys: [[7.4, -1.3, 1.35, -5.3, 0.1, 1.15, 1.4, 62], [8.5, -1.2, 1.3, -5.2, 0.1, 1.15, 1.7, 62], [10, -0.3, 1.4, -2.9, 0, 1.1, 5.6, 61], [11.1, 0.6, 1.45, 0.2, -1.5, 1.1, 9.6, 60], [11.9, 0.8, 1.45, 1.0, -2.8, 1.1, 11, 60]] },
  ],
  run(w, d) {
    const { car } = w;
    const homes = homesOf(w);
    const lamps = lampsOf(w);
    const fob = propMesh('key')!;
    fob.castShadow = false;
    // The one thing the light finds in the dark.
    const lit = (fob.material as THREE.MeshStandardMaterial).clone();
    lit.envMap = w.scene.environment;
    lit.envMapIntensity = 1.5;
    fob.material = lit;
    w.loose.push(lit);
    w.scene.add(fob);
    const door = w.set.node('door');
    const shut = door.position.y;
    const [TAKEN, CHIRP, OPEN, RAISED, START, GO] = [1.55, 1.7, 1.75, 3.95, 6.5, 8.5];
    const NIGHT = new THREE.Color(0.13, 0.155, 0.24);
    const tint = new THREE.Color();
    const tyre = new THREE.Vector3();
    const base = { hemi: w.lights.hemi.intensity, key: w.lights.key.intensity, rim: w.lights.rim.intensity, lamp: w.lights.lamp.intensity, env: w.scene.environmentIntensity };
    let voice: EngineVoice | null = null;
    let seen = -1;
    let speed = 0;
    let way = 0;
    const axle = homes[2].z;
    const BENDS = GO + 1.5; // s, about where the turn begins
    const day = (k: number) => {
      w.set.dim(tint.copy(NIGHT).lerp(new THREE.Color(1, 1, 1), k), 1);
      w.set.opacity('daylight', k);
      w.set.opacity('door_rays', k * 0.9);
      w.set.opacity('rays', 0.15 + 0.85 * k);
      w.lights.hemi.intensity = base.hemi * lerp(0.12, 1.05, k);
      w.lights.rim.intensity = base.rim * lerp(0.5, 0.8, k);
      w.lights.lamp.intensity = base.lamp * lerp(0.1, 1, k);
      w.lights.key.intensity = base.key * lerp(0.05, 1.25, k);
      w.scene.environmentIntensity = base.env * lerp(0.2, 1.1, k);
    };
    // The day comes in through the door: from the front, low.
    w.lights.key.position.set(1.6, 4.2, 8.2);
    w.lights.key.color.setHex(0xfff0d8);
    return {
      cues: [
        [0.15, () => d.sound('jingle')], [1.1, () => d.sound('jingle')],
        [CHIRP, () => d.sound('chirp')],
        [OPEN, () => d.sound('door')],
        [START, () => {
          voice = d.engine();
          d.sound('bang');
          d.jolt(0.25);
        }],
        [GO, () => d.sound('squeal')],
        [BENDS, () => d.sound('squeal')],
        [5.0, () => d.sound('shine')],
        [10.9, () => voice?.stop(0.6)],
      ],
      frame(t, dt) {
        const lift = smooth(span(t, OPEN, RAISED));
        door.position.y = shut + DOOR_H * lift;
        const light = smooth(span(t, OPEN + 0.1, RAISED));
        day(light);
        setContour(car, 1.1 * (1 - light));
        // A gleam along the dark flank, and one more in full light.
        const [gleam, shine] = [span(t, 0.1, 1.6), span(t, 4.9, 7.0)];
        setSweep(car, lerp(-2.6, 2.8, t < TAKEN ? gleam : shine), t < TAKEN ? 0.35 * Math.sin(Math.PI * gleam) : 0.8 * Math.sin(Math.PI * shine));
        // The picture in the lacquer follows the door, in a few steps.
        const step = Math.floor(light * 8);
        if (step !== seen) {
          seen = step;
          w.mirror();
        }
        // The key, close to the lens; then a hand takes it.
        fob.visible = t < TAKEN;
        const take = span(t, 1.15, TAKEN);
        const cam = w.camera;
        const near = 0.36 * Math.tan((36 * Math.PI) / 360) / Math.tan((cam.fov * Math.PI) / 360);
        fob.position.set(cam.aspect < 1 ? 0 : -0.045, 0.075 + smooth(take) * 0.25 + (1 - out(span(t, 0, 0.45))) * 0.2, -near).applyMatrix4(cam.matrixWorld);
        fob.quaternion.copy(cam.quaternion);
        fob.rotateZ(0.32 * Math.sin(t * 3.1) * Math.exp(-t * 0.35));
        fob.rotateY(0.6 * Math.sin(t * 1.7 + 0.5));
        const blink = (t > CHIRP && t < CHIRP + 0.12) || (t > CHIRP + 0.2 && t < CHIRP + 0.35) ? 1 : 0;
        const run = t > START ? 0.65 + 1.0 * Math.exp(-(t - START) * 3) : 0;
        lamps(Math.max(blink, run), Math.max(blink, t > START ? (t < GO ? 1.1 : 0.6) : 0));
        const s = t - GO;
        const round = driveOff(w, axle, way, 0.16);
        if (s > 0 && (speed < BEND_SPEED || round === 1)) speed += dt * 7.5;
        way += speed * dt;
        const bend = Math.sin(Math.PI * round);
        for (const i of [0, 1]) car.wheels[i].pivot.rotation.y = -0.34 * smooth(span(axle + way, BEND.at - 1.6, BEND.at)) * (1 - smooth(span(round, 0.6, 1)));
        for (const { spin } of car.wheels) spin.rotation.x = way / 0.385 + Math.max(0, s) ** 2 * (s < 0.7 ? 6 : 2.94);
        settle(w, homes, t > START ? Math.sin(t * 61) * 0.0011 : 0, s > 0 ? -0.018 * smooth(span(s, 0, 0.25)) : 0, spring(t - START, 15, 3.4) * 0.02 - 0.03 * bend);
        voice?.rev(s < 0 ? 0.12 + 0.75 * smooth(span(t, START, START + 0.25)) * (1 - smooth(span(t, START + 0.4, START + 0.9))) : Math.min(1, 0.55 + s * 0.35), s < 0 ? 1.5 : 1.6 * Math.exp(-Math.max(0, s - 0.6) * 0.75));
        if ((t > START && t < START + 0.3) || (s > 0 && s < 0.5)) flames(w, 1);
        if (s > 0 && s < 0.9) for (const i of [2, 3]) w.fx.emit(1.6, { at: [homes[i].x, 0.08, homes[i].z + way - 0.3], vel: [0, 0.35, -1.6], jitter: 0.5, size: 0.3, grow: 1.1, life: 1.9, color: 0xe6e0d6, alpha: 0.13, drag: 1.5 });
        if (bend > 0.15) for (const i of [2, 3]) {
          const { x, z } = tyre.set(homes[i].x, 0, homes[i].z).applyAxisAngle(UP, car.group.rotation.y).add(car.group.position);
          w.fx.emit(1.4 * bend, { at: [x, 0.08, z], vel: [0.5, 0.35, 0.3], jitter: 0.5, size: 0.3, grow: 1.1, life: 1.6, color: 0xe6e0d6, alpha: 0.13, drag: 1.5 });
        }
        d.black(smooth(span(t, 10.95, 11.45)));
      },
    };
  },
};

export const SCRIPTS: Record<BuildStep, Script> = { shell, wheels, engine, paint, bumper, extras, key };
