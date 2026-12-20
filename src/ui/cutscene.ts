import * as THREE from 'three';
import './cutscene.css';
import { createPedCrowd, pickLook, type PedPose } from '../world/pedRig';
import { CLIPS, type Archetype, type Clip } from '../world/pedCast';
import { anchorById, anchorsNear } from '../world/tiles/anchors';
import type { Vec3 } from '../world/tiles/anchorTypes';
import type { CutsceneBeat, CutsceneRequest } from '../game/missions/contract';
import { devScenes } from '../game/missions/stories';
import { devMoments, devMomentsReset } from '../game/missions/moments';
import type { L10n, Voice } from '../game/types';
import type { VoiceHold } from '../game/voice';
import { tx } from '../game/lang';
import { asArchetype, speakerFor } from '../fx/doorFigure';

// Code-driven cutscenes (S6, reused by the S8 FTUE): letterbox, a held shot from the anchor's camera mark, street-cast
// figures on the character marks and the beats spoken one after another. Skippable; the shift's clocks wait for onDone.
// The voice is held for the whole scene (VoiceHold): YOLDAŞ's calls and chatter neither cut a beat nor queue behind it.

const BLEND = 0.6; // s, chase cam → a nearby shot and back
// A shot farther than this from the chase camera is reached by a dip to black instead: a blend would sweep the
// camera through the buildings in between.
const CUT_DIST = 12; // m
const DIP_OUT = 0.22; // s to black
const DIP_IN = 0.32; // s from black
const LEAD_IN = 0.15; // s of the settled shot before the first beat
const BEAT_GAP = 0.35; // s between one beat's last word and the next beat
const END_HOLD = 0.7; // s on the shot after the last beat, its subtitle still up
const MIN_SECONDS = 6; // safety cap floor (scene.maxSeconds raises it)
// Safety cap ceiling, below shift.ts CUTSCENE_TIMEOUT (30 s), which resumes the shift on its own.
const MAX_SECONDS = 22;
const READ_RATE = 14; // chars/s: estimate of a beat without a voice clip (subtitle or speech synthesis)
const BEAT_PAD = 1.2; // s per beat: clip load and the voice's own gaps
const MIN_BEAT_SHARE = 0.5; // of the read-rate estimate: a beat lasts at least this long
const UNSTARTED = 3; // s: a beat the voice never started runs on the clock alone after this
const SKIP_GRACE = 0.6; // s: the key or tap that triggered the scene (or a thumb on the gas) must not skip it
// A slow push-in over the held shot, so a 10 s line is not a still frame.
const PUSH = 0.7; // m toward the look point
const PUSH_FOV = 0.06; // share of the fov narrowed
const PUSH_TIME = 10; // s
const STOP_DECEL = 6; // m/s²: braking estimate for where the car comes to rest (shot beside the car); low = short of it
const STOP_MAX = 25; // m
const MAX_CAST = 4;
// A beat's gesture: a known pedRig clip, else the plain talk clip (a typo in stories.ts must not break the rig).
const actClip = (act: string | undefined): Clip => (act && (CLIPS as readonly string[]).includes(act) ? (act as Clip) : 'talk');
const BASKET_DROP = 2.5; // s from the balcony rail to the sidewalk
const CAR_TOP = 1.5; // m above the car's origin: the middle of the roof and its box
const CAR_CLEAR = 1.3; // m a sight line keeps from that point
const BALCONY_MAX = 7; // m above the door (first or second floor): higher balconies get the voice from above, no figure
const BALCONY_STAND = 0.5; // m out from the facade: where the figure stands on a balcony module
const BALCONY_RAIL = 1.1; // m out from the facade: the basket's rope
const BALCONY_STREET = 2.2; // m out from the basket's rope: where the other figures watch from
const SIDE_STEP = 1.1; // m between figures that share a door
const DOOR_OUT = 1; // m further out from the facade for every figure but the first
const DOOR_CLEAR = 0.4; // m off the door plane: a figure on the plane is in the wall, and the staging then moves it
// along the facade into the door dressing (pots, crates baked into the ground-floor module)
// Staging against the world (StageProbe): a figure whose mark is inside geometry (a wall, a statue's rock, a bench,
// the player's car) moves to the nearest free spot within CLEAR_RINGS that stands on ground at about its height.
const CLEAR_RINGS = [0.35, 0.7, 1.05, 1.4, 1.9, 2.5, 3.2]; // m
const CLEAR_DIRS = 12;
const CLEAR_STEP = 0.5; // m of height the free spot's ground may differ from the mark's
const CAST_GAP = 0.9; // m between two figures
const CAST_SEP = 0.65; // m sideways, seen from the camera, between two figures (else one hides the other)
const FAR_STAGE = 30; // m from the car: the stage's colliders are built before testing it
// Framing: a cast farther than FRAME_FAR from the camera mark is approached to FRAME_NEAR (when the way is clear).
const FRAME_FAR = 11; // m
const FRAME_NEAR = 9; // m
const SWING = [0.45, -0.45, 0.9, -0.9]; // rad around the speaker when the car (or a wall) hides them from the mark
const HEAD = 1.5; // m above the feet: where the camera has to see a figure
const KEEP_OUT_CAST = 1.8; // m around each figure: no street pedestrians in the scene
const KEEP_OUT_LINE = 1.5; // m around the camera's line to the cast
const ROLE_ARCH: Record<string, Archetype> = {
  customer: 'kadin', kapici: 'amca', fishmonger: 'amca', courier: 'genc_m', neighbour: 'teyze', friend: 'genc_m', passenger: 'genc_f',
};
const SKIP: L10n = { en: 'Skip ›', tr: 'Geç ›' };
const UP = new THREE.Vector3(0, 1, 0);

type Shot = { p: THREE.Vector3; look: THREE.Vector3; fov: number };
type Actor = { role: string; pose: PedPose; mix: number };
type Phase = 'idle' | 'in' | 'hold' | 'out';

// What the scene needs to know about the world to stage its figures (main.ts implements it with the physics world).
export interface StageProbe {
  near(x: number, z: number): void; // build the colliders around a stage far from the car before testing it
  blocked(x: number, y: number, z: number): boolean; // a standing person with feet at (x, y, z) overlaps something solid
  ground(x: number, y: number, z: number): number | null; // floor height under a point (looks ~1 m up and down)
  clear(a: THREE.Vector3, b: THREE.Vector3): boolean; // nothing solid (the car included) between two points
  keepOut(spots: readonly { x: number; z: number; r: number }[]): void; // street pedestrians stay out of these circles
  // The balcony module on the facade through (x, z) facing (ox, oz) nearest that point, higher than minY (its floor
  // point on the facade), if any.
  balcony(x: number, z: number, ox: number, oz: number, minY: number): { x: number; y: number; z: number } | null;
}

export interface CutscenePlayer {
  play(req: CutsceneRequest, onDone: () => void): void;
  ownsCamera(): boolean; // blend-in and the shot: the chase camera stays off
  active(): boolean; // driving input is suspended (until the blend back starts)
  update(dt: number, car: THREE.Object3D): void; // after the chase camera
}

export function createCutscenePlayer(
  scene: THREE.Scene, camera: THREE.PerspectiveCamera, voice: Voice & VoiceHold, root: HTMLElement, probe?: StageProbe,
): CutscenePlayer {
  const crowd = createPedCrowd(scene, MAX_CAST, true);
  const actors: Actor[] = Array.from({ length: MAX_CAST }, () => ({
    role: '', mix: 0,
    pose: { arch: 'genc_m', kid: false, x: 0, y: 0, z: 0, yaw: 0, pitch: 0, roll: 0, clipA: 'idle', tA: 0, clipB: 'talk', tB: 0, mix: 0, look: new Float32Array(18) },
  }));
  const poses = actors.map((a) => a.pose);
  let cast = 0;

  // Balcony basket: a box on a rope. In the scene from the start so the shader warm-up compiles it.
  const basket = new THREE.Group();
  const box = new THREE.Mesh(new THREE.BoxGeometry(0.4, 0.28, 0.4), new THREE.MeshStandardMaterial({ color: 0x9a6b3a, roughness: 0.9 }));
  const rope = new THREE.Mesh(new THREE.BoxGeometry(0.015, 1, 0.015), new THREE.MeshStandardMaterial({ color: 0xd8d0c0, roughness: 1 }));
  basket.add(box, rope);
  basket.visible = false;
  scene.add(basket);
  let basketTop = 0, basketBottom = 0;

  const bars = document.createElement('div');
  bars.className = 'cs-bars';
  const hint = document.createElement('div');
  hint.className = 'cs-skip';
  bars.append(hint);
  const fadeEl = document.createElement('div');
  fadeEl.className = 'cs-fade';
  root.append(bars, fadeEl);
  let fadeShown = 0;
  function fade(v: number) {
    const q = Math.round(Math.min(Math.max(v, 0), 1) * 50) / 50;
    if (q === fadeShown) return;
    fadeShown = q;
    fadeEl.style.opacity = String(q);
  }

  let phase: Phase = 'idle';
  let req: CutsceneRequest | null = null;
  let done: (() => void) | null = null;
  let t = 0; // s since play (in, hold) or since the way back started (out)
  let maxT = MIN_SECONDS;
  let dip = false; // reach the shot through black (far from the chase camera)
  let inLen = BLEND; // s until the shot is settled
  let outDip: boolean | null = null; // decided on the first frame back, once the chase camera has a pose
  let incar = false; // the shot follows the car instead of a fixed mark
  const shot: Shot = { p: new THREE.Vector3(), look: new THREE.Vector3(), fov: 50 };
  const shotQ = new THREE.Quaternion();
  const camP = new THREE.Vector3();
  const fromP = new THREE.Vector3();
  const fromQ = new THREE.Quaternion();
  let fromFov = 50;
  const m4 = new THREE.Matrix4();
  const fwd = new THREE.Vector3();
  let prevX = 0, prevZ = 0, carSpeed = 0; // m/s, from frame to frame (where the car will come to rest)

  let beat = -1;
  let beatT = 0;
  let beatSeen = false;
  let gap = 0;
  let talker = -1;
  let pendingStage = false; // placed on the first update, where the car is known

  const v3 = (p: Vec3) => new THREE.Vector3(p[0], p[1], p[2]);
  const archOf = (role: string, given?: string) => asArchetype(req?.scene.cast?.[role] ?? given, ROLE_ARCH[role] ?? 'genc_m');

  function addActor(role: string, x: number, y: number, z: number, yaw: number, arch?: string) {
    if (cast >= MAX_CAST) return;
    const a = actors[cast++];
    a.role = role;
    a.mix = 0;
    Object.assign(a.pose, { arch: archOf(role, arch), x, y, z, yaw });
    let seed = 1 + Math.floor(Math.random() * 100000);
    pickLook(a.pose.arch, false, () => ((seed = (seed * 16807) % 2147483647) - 1) / 2147483646, a.pose.look);
  }

  // Roles the scene talks about (beats and cast), customer first when nothing names one.
  function roles(): string[] {
    const s = req!.scene;
    const out = new Set<string>([...Object.keys(s.cast ?? {}), ...s.beats.flatMap((b) => (b.role && b.role !== 'off' ? [b.role] : []))]);
    return out.size ? [...out] : ['customer'];
  }

  function carFrame(car: THREE.Object3D) {
    fwd.set(0, 0, 1).applyQuaternion(car.quaternion).setY(0).normalize();
    return { x: car.position.x, y: car.position.y, z: car.position.z, fx: fwd.x, fz: fwd.z };
  }

  // right of a heading (0 = +Z) is (-cos h, sin h); forward is (sin h, cos h)
  // In-car (phone calls): a front three-quarter from the road side, the driver's side, with the car filling the frame.
  function setCarShot(car: THREE.Object3D) {
    const c = carFrame(car);
    const rx = -c.fz, rz = c.fx;
    shot.p.set(c.x - rx * 3.2 + c.fx * 2.8, c.y + 1.4, c.z - rz * 3.2 + c.fz * 2.8);
    shot.look.set(c.x - rx * 0.3 + c.fx * 0.2, c.y + 0.9, c.z - rz * 0.3 + c.fz * 0.2);
    shot.fov = 40;
  }

  let fixed = 0; // leading actors staged on purpose off the ground (the balcony figure): never moved

  function stage(car: THREE.Object3D) {
    carTop.set(car.position.x, car.position.y + CAR_TOP, car.position.z);
    placeCast(car);
    if (!incar) {
      settleCast();
      frame();
      face();
      keepPedsOut();
    }
  }

  function placeCast(car: THREE.Object3D) {
    const s = req!.scene;
    cast = 0;
    fixed = 0;
    incar = false;
    basket.visible = false;
    const id = req!.doorAnchor ?? s.anchor;
    const a = s.template === 'incar' || !id ? undefined : anchorById(id);
    if (s.template === 'incar') {
      incar = true;
      setCarShot(car);
      return;
    }
    if (a && Math.hypot(a.p[0] - car.position.x, a.p[2] - car.position.z) > FAR_STAGE) probe?.near(a.p[0], a.p[2]);
    if (a?.type === 'cutscene') {
      shot.p.copy(v3(a.cam.p));
      shot.look.copy(v3(a.cam.look));
      shot.fov = a.cam.fov;
      for (const mk of a.marks) addActor(mk.role, mk.p[0], mk.p[1], mk.p[2], mk.heading);
      const first = a.marks[0] ?? { p: a.p, heading: a.heading };
      const h = first.heading;
      for (const e of s.extraMarks ?? []) {
        addActor(e.role, first.p[0] - Math.cos(h) * e.dx + Math.sin(h) * e.dz, first.p[1], first.p[2] + Math.sin(h) * e.dx + Math.cos(h) * e.dz, e.heading, e.archetype);
      }
      return;
    }
    if (a?.type === 'door' || a?.type === 'pickup') {
      shot.p.copy(v3(a.cam.p));
      shot.look.copy(v3(a.cam.look));
      shot.fov = a.cam.fov;
      const out = a.heading + Math.PI; // facing the street
      const [dx, dy, dz] = a.door;
      const list = roles();
      if (s.template === 'balcony' && a.type === 'door' && a.balcony) {
        const b = a.balcony;
        const ox = Math.sin(out), oz = Math.cos(out);
        // The anchor's balcony data predates the dressed facades: the figure stands on the real balcony module nearest
        // the door on that facade and the basket hangs from its rail. Without one the basket comes down alone from
        // the anchor's height and the voice comes from above (never a figure in the air or in the wall).
        const found = probe?.balcony(dx, dz, ox, oz, dy + 2.5);
        const real = found && found.y - dy <= BALCONY_MAX ? found : null; // a top-floor figure is a speck
        let rx = b.basket[0], rz = b.basket[2];
        basketTop = b.basket[1] + b.height;
        if (real) {
          rx = real.x + ox * BALCONY_RAIL;
          rz = real.z + oz * BALCONY_RAIL;
          basketTop = real.y + 1;
          addActor(list[0], real.x + ox * BALCONY_STAND, real.y, real.z + oz * BALCONY_STAND, out);
          fixed = 1;
        }
        basketBottom = (probe?.ground(rx, b.basket[1], rz) ?? b.basket[1]) + 0.14;
        basket.position.set(rx, basketTop, rz);
        basket.visible = true;
        shot.look.set(rx, (basketTop + basketBottom) / 2 + 1, rz);
        shot.fov = a.cam.fov + 6;
        list.shift();
        // the rest stand in the street under the balcony, looking up at it
        list.forEach((role, i) => {
          const fx = rx + ox * BALCONY_STREET + Math.cos(a.heading) * (i + 1) * SIDE_STEP;
          const fz = rz + oz * BALCONY_STREET - Math.sin(a.heading) * (i + 1) * SIDE_STEP;
          addActor(role, fx, basketBottom - 0.14, fz, Math.atan2(rx - fx, rz - fz));
        });
        return;
      }
      list.forEach((role, i) => {
        if (role === 'kapici' && a.type === 'door' && a.kapici) {
          addActor(role, a.kapici.p[0], a.kapici.p[1], a.kapici.p[2], a.kapici.heading);
          return;
        }
        // the first at the door, the rest beside it a step out on the pavement: the pots and crates that flank
        // doors stand against the facade, and a step apart the two are not seen in line
        const off = i * SIDE_STEP, fwd = DOOR_CLEAR + (i ? DOOR_OUT : 0);
        addActor(role, dx - Math.cos(a.heading) * off + Math.sin(out) * fwd, dy, dz + Math.sin(a.heading) * off + Math.cos(out) * fwd, out);
      });
      return;
    }
    // No anchor: the cast on the sidewalk where the car will come to rest, filmed from the road ahead of it, so the
    // car rolls into the frame and the figures are seen from the front (not from behind, out of the facade).
    const c = carFrame(car);
    const rx = -c.fz, rz = c.fx;
    const stop = Math.min((carSpeed * carSpeed) / (2 * STOP_DECEL), STOP_MAX);
    const sx = c.x + c.fx * stop, sz = c.z + c.fz * stop;
    const faceX = sx + c.fx * 3, faceZ = sz + c.fz * 3; // between the car and the camera
    roles().forEach((role, i) => {
      const x = sx + rx * 2.5 + c.fx * (1 - i * SIDE_STEP), z = sz + rz * 2.5 + c.fz * (1 - i * SIDE_STEP);
      addActor(role, x, c.y - 0.4, z, Math.atan2(faceX - x, faceZ - z));
    });
    shot.p.set(sx - rx * 0.5 + c.fx * 7, c.y + 1.6, sz - rz * 0.5 + c.fz * 7);
    shot.look.set(sx + rx * 1.8 + c.fx * 0.5, c.y + 1, sz + rz * 1.8 + c.fz * 0.5);
    shot.fov = 42;
  }

  const head = new THREE.Vector3();
  // The roof box has no collider: the probe's rays pass through it, so a sight line is also kept off the car's top.
  const carTop = new THREE.Vector3();
  const seg = new THREE.Line3();
  const near = new THREE.Vector3();
  const pastCar = (a: THREE.Vector3, b: THREE.Vector3) => seg.set(a, b).closestPointToPoint(carTop, true, near).distanceTo(carTop) > CAR_CLEAR;
  const headOf = (p: PedPose) => head.set(p.x, p.y + HEAD, p.z);

  // Every figure out of the geometry: kept where it stands if that is free, else the nearest free spot (seen from the
  // camera if possible) on ground within CLEAR_STEP of its mark, never on top of another figure.
  function settleCast() {
    if (!probe) return;
    const placed: PedPose[] = actors.slice(0, fixed).map((a) => a.pose);
    for (let i = fixed; i < cast; i++) {
      const p = actors[i].pose;
      const spot = freeSpot(p.x, p.y, p.z, placed, true) ?? freeSpot(p.x, p.y, p.z, placed, false);
      if (spot) [p.x, p.y, p.z] = spot;
      placed.push(p);
    }
  }

  // (px, pz) and q seen one behind the other from the camera
  function inLine(px: number, pz: number, q: PedPose): boolean {
    const ux = q.x - shot.p.x, uz = q.z - shot.p.z;
    const n = Math.hypot(ux, uz) || 1;
    return Math.abs((px - shot.p.x) * uz - (pz - shot.p.z) * ux) / n < CAST_SEP;
  }

  function freeSpot(x: number, y: number, z: number, placed: PedPose[], seen: boolean): [number, number, number] | null {
    const ok = (px: number, pz: number): [number, number, number] | null => {
      const g = probe!.ground(px, y, pz);
      if (g == null || Math.abs(g - y) > CLEAR_STEP) return null;
      if (placed.some((q) => Math.hypot(q.x - px, q.z - pz) < CAST_GAP)) return null;
      if (probe!.blocked(px, g, pz)) return null;
      if (seen && !probe!.clear(shot.p, head.set(px, g + HEAD, pz))) return null;
      if (seen && placed.some((q) => inLine(px, pz, q))) return null;
      return [px, g, pz];
    };
    const here = ok(x, z);
    if (here) return here;
    for (const r of CLEAR_RINGS) {
      for (let k = 0; k < CLEAR_DIRS; k++) {
        const ang = (k / CLEAR_DIRS) * Math.PI * 2;
        const s = ok(x + Math.sin(ang) * r, z + Math.cos(ang) * r);
        if (s) return s;
      }
    }
    return null;
  }

  // The shot shows the cast: a far camera mark moves in along its line, and a speaker hidden behind the car or a
  // wall gets the camera swung round them (same distance and height) to the first clear angle.
  function frame() {
    if (!probe || cast === 0) return;
    const speakers = actors.slice(0, cast).filter((a) => a.role !== 'courier');
    const list = (speakers.length ? speakers : actors.slice(0, cast)).map((a) => a.pose);
    const c = new THREE.Vector3();
    for (const p of list) c.add(headOf(p));
    c.divideScalar(list.length);
    const flat = Math.hypot(c.x - shot.p.x, c.z - shot.p.z);
    if (flat > FRAME_FAR) {
      const k = 1 - FRAME_NEAR / flat;
      const np = new THREE.Vector3(shot.p.x + (c.x - shot.p.x) * k, shot.p.y, shot.p.z + (c.z - shot.p.z) * k);
      if (probe.clear(shot.p, np) && probe.clear(np, c)) shot.p.copy(np);
    }
    // head and waist: a car in front that leaves only a head over its roof does not count as seen
    const seen = (cam: THREE.Vector3, p: PedPose) =>
      probe!.clear(cam, headOf(p)) && pastCar(cam, head) && probe!.clear(cam, head.set(p.x, p.y + 0.9, p.z)) && pastCar(cam, head);
    const seesAll = (cam: THREE.Vector3) => list.every((p) => seen(cam, p));
    if (!seesAll(shot.p)) {
      const dx = shot.p.x - c.x, dz = shot.p.z - c.z;
      for (const a of SWING) {
        const np = new THREE.Vector3(c.x + dx * Math.cos(a) - dz * Math.sin(a), shot.p.y, c.z + dx * Math.sin(a) + dz * Math.cos(a));
        if (!probe.clear(c, np) || !seesAll(np)) continue;
        shot.p.copy(np);
        shot.look.set(c.x, c.y - 0.2, c.z);
        break;
      }
    }
    inFrame(actors.slice(0, cast).map((a) => a.pose), c);
  }

  // Every figure head to toe inside the frame (the landmark a mark looks at may sit above them): the look point
  // turns toward the cast in steps, then the fov opens a little.
  const testCam = new THREE.PerspectiveCamera();
  const ndc = new THREE.Vector3();
  function inFrame(list: PedPose[], c: THREE.Vector3) {
    const fits = () => {
      testCam.position.copy(shot.p);
      testCam.fov = shot.fov * (1 - PUSH_FOV); // the push-in narrows it by the end
      testCam.aspect = camera.aspect;
      testCam.updateProjectionMatrix();
      testCam.lookAt(shot.look);
      testCam.updateMatrixWorld();
      return list.every((p) =>
        [0.6, 1.8].every((h) => {
          ndc.set(p.x, p.y + h, p.z).project(testCam);
          // the letterbox covers the edges, the subtitle the bottom fifth
          return ndc.z < 1 && Math.abs(ndc.x) < 0.9 && ndc.y < 0.8 && ndc.y > -0.6;
        }),
      );
    };
    if (fits()) return;
    const from = shot.look.clone();
    const to = new THREE.Vector3(c.x, c.y - HEAD + 1.1, c.z);
    for (const k of [0.3, 0.55, 0.8, 1]) {
      shot.look.lerpVectors(from, to, k);
      if (fits()) return;
    }
    for (let i = 0; i < 3 && !fits(); i++) shot.fov += 5;
  }

  // Who looks where: a lone figure faces the camera (the courier stands about there); two or more turn to each
  // other, opened a little toward the camera so faces read. The courier mark faces the nearest speaker.
  const OPEN = 0.35; // share of the turn from "at the others" toward "at the camera"
  function face() {
    const turn = (from: number, to: number) => from + (Math.atan2(Math.sin(to - from), Math.cos(to - from)));
    const speakers = actors.slice(fixed, cast).filter((a) => a.role !== 'courier');
    for (let i = fixed; i < cast; i++) {
      const a = actors[i];
      const p = a.pose;
      const toCam = Math.atan2(shot.p.x - p.x, shot.p.z - p.z);
      const others = (a.role === 'courier' ? speakers : speakers.filter((o) => o !== a)).map((o) => o.pose);
      if (!others.length) {
        p.yaw = toCam;
        continue;
      }
      const near = a.role === 'courier' ? [others.reduce((b, o) => (Math.hypot(o.x - p.x, o.z - p.z) < Math.hypot(b.x - p.x, b.z - p.z) ? o : b))] : others;
      const ox = near.reduce((s, o) => s + o.x, 0) / near.length, oz = near.reduce((s, o) => s + o.z, 0) / near.length;
      const toOthers = Math.atan2(ox - p.x, oz - p.z);
      p.yaw = a.role === 'courier' ? toOthers : toOthers + (turn(toOthers, toCam) - toOthers) * OPEN;
    }
  }

  // Street pedestrians stay out of the cast's spots and the camera's line to them while the scene plays.
  function keepPedsOut() {
    if (!probe) return;
    const spots: { x: number; z: number; r: number }[] = [];
    let cx = 0, cz = 0;
    for (let i = 0; i < cast; i++) {
      const p = actors[i].pose;
      spots.push({ x: p.x, z: p.z, r: KEEP_OUT_CAST });
      cx += p.x / cast;
      cz += p.z / cast;
    }
    if (!cast) [cx, cz] = [shot.look.x, shot.look.z];
    const len = Math.hypot(cx - shot.p.x, cz - shot.p.z);
    for (let d = 0; d <= len; d += KEEP_OUT_LINE) {
      const k = len ? d / len : 0;
      spots.push({ x: shot.p.x + (cx - shot.p.x) * k, z: shot.p.z + (cz - shot.p.z) * k, r: KEEP_OUT_LINE });
    }
    probe.keepOut(spots);
  }

  function startBeat(i: number) {
    beat = i;
    beatT = 0;
    beatSeen = false;
    const b = req!.scene.beats[i];
    const named = b.role ? actors.slice(0, cast).findIndex((a) => a.role === b.role) : -1;
    // A named role that is not on stage (the balcony figure without a balcony) speaks off screen.
    talker = b.speaker === 'yoldas' ? -1 : named >= 0 ? named : b.role ? -1 : actors.slice(0, cast).findIndex((a) => a.role !== 'courier');
    for (let k = 0; k < cast; k++) actors[k].pose.clipB = k === talker ? actClip(b.act) : 'talk';
    voice.sayBeat(b.line, { speaker: speakerFor(b.speaker, b.label) });
  }

  // The beat's line has been said (its subtitle may linger; the next beat replaces it).
  function beatOver(): boolean {
    if (voice.speaking()) {
      beatSeen = true;
      return false;
    }
    // a voice that stopped at once (no clip, a failed load) must not flash the subtitle past
    if (beatSeen) return beatT >= (tx(req!.scene.beats[beat].line).length / READ_RATE) * MIN_BEAT_SHARE;
    return beatT > tx(req!.scene.beats[beat].line).length / READ_RATE + BEAT_PAD + UNSTARTED;
  }

  function finish() {
    phase = 'out';
    t = 0;
    outDip = null;
    fromP.copy(camera.position);
    fromQ.copy(camera.quaternion);
    fromFov = camera.fov;
    cast = 0;
    crowd.draw(poses, 0);
    probe?.keepOut([]);
    basket.visible = false;
    bars.classList.remove('on');
    root.classList.remove('cs-on');
    // Before onDone: the shift's resume lines (re_picked_up…) must get through.
    voice.hold(false);
    const cb = done;
    done = null;
    req = null;
    cb?.();
  }

  function skip() {
    if ((phase === 'in' || phase === 'hold') && t > SKIP_GRACE && !voice.paused()) finish();
  }
  addEventListener('keydown', (e) => {
    if (!e.repeat && (e.code === 'Space' || e.code === 'Enter')) skip();
  });
  bars.addEventListener('pointerdown', skip);

  const ease = (x: number) => x * x * (3 - 2 * x);

  // Safety cap: each beat's clip length (READ_RATE without a clip), plus the way in, the gaps and the end hold.
  function capFor(r: CutsceneRequest): number {
    const beats = r.scene.beats;
    const beatLen = (b: CutsceneBeat) => voice.beatSeconds(b.line, { speaker: speakerFor(b.speaker, b.label) }) ?? tx(b.line).length / READ_RATE;
    const read = beats.reduce((s, b) => s + beatLen(b) + BEAT_PAD, 0);
    const est = DIP_OUT + DIP_IN + LEAD_IN + read + Math.max(beats.length - 1, 0) * BEAT_GAP + END_HOLD;
    return Math.min(MAX_SECONDS, Math.max(r.scene.maxSeconds ?? MIN_SECONDS, est));
  }

  function pose(p: THREE.Vector3, q: THREE.Quaternion, fov: number) {
    camera.position.copy(p);
    camera.quaternion.copy(q);
    camera.fov = fov;
  }

  const player: CutscenePlayer = {
    play(r, onDone) {
      if (phase === 'in' || phase === 'hold') finish();
      req = r;
      done = onDone;
      maxT = capFor(r);
      fromP.copy(camera.position);
      fromQ.copy(camera.quaternion);
      fromFov = camera.fov;
      phase = 'in';
      t = 0;
      gap = 0;
      beat = -1;
      talker = -1;
      // Stops YOLDAŞ mid-word and drops her queue; nothing but the beats plays until finish().
      voice.hold(true);
      for (const b of r.scene.beats) voice.prefetchBeat(b.line, { speaker: speakerFor(b.speaker, b.label) });
      hint.textContent = tx(SKIP);
      fade(0); // a scene right after another one's dip back
      bars.classList.add('on');
      root.classList.add('cs-on');
      pendingStage = true;
    },
    ownsCamera: () => phase === 'in' || phase === 'hold',
    active: () => phase === 'in' || phase === 'hold',
    update(dt, car) {
      if (dt > 0) carSpeed = Math.hypot(car.position.x - prevX, car.position.z - prevZ) / dt;
      prevX = car.position.x;
      prevZ = car.position.z;
      if (phase === 'idle') return;
      // Pause menu (or a garage stop): the scene waits with the voice; the camera keeps its pose.
      if (voice.paused()) return;
      // The shift was left (voice.stop() ends the hold): drop the scene; the way back starts next frame.
      if (phase !== 'out' && !voice.held()) return finish();
      t += dt;
      if (phase === 'out') {
        // the chase camera has written this frame's pose: go from the held shot back to it
        outDip ??= fromP.distanceTo(camera.position) > CUT_DIST;
        if (outDip) {
          if (t < DIP_OUT) pose(fromP, fromQ, fromFov);
          fade(t < DIP_OUT ? t / DIP_OUT : 1 - (t - DIP_OUT) / DIP_IN);
        } else {
          const w = ease(Math.min(t / BLEND, 1));
          camera.position.lerpVectors(fromP, camera.position, w);
          camera.quaternion.slerpQuaternions(fromQ, camera.quaternion, w);
          camera.fov = fromFov + (camera.fov - fromFov) * w;
        }
        camera.updateProjectionMatrix();
        camera.updateMatrixWorld();
        if (t >= (outDip ? DIP_OUT + DIP_IN : BLEND)) {
          phase = 'idle';
          fade(0);
        }
        return;
      }
      if (pendingStage) {
        pendingStage = false;
        stage(car);
        dip = fromP.distanceTo(shot.p) > CUT_DIST;
        inLen = dip ? DIP_OUT + DIP_IN : BLEND;
      }
      if (incar) setCarShot(car);
      const k = ease(Math.min(Math.max(t - inLen, 0) / PUSH_TIME, 1));
      camP.subVectors(shot.look, shot.p).normalize().multiplyScalar(PUSH * k).add(shot.p);
      const fov = shot.fov * (1 - PUSH_FOV * k);
      m4.lookAt(camP, shot.look, UP);
      shotQ.setFromRotationMatrix(m4);
      if (dip) {
        // hold the last chase frame while it goes black, cut, then come up on the shot
        if (t < DIP_OUT) pose(fromP, fromQ, fromFov);
        else pose(camP, shotQ, fov);
        fade(t < DIP_OUT ? t / DIP_OUT : 1 - (t - DIP_OUT) / DIP_IN);
      } else {
        const w = ease(Math.min(t / BLEND, 1));
        camera.position.lerpVectors(fromP, camP, w);
        camera.quaternion.slerpQuaternions(fromQ, shotQ, w);
        camera.fov = fromFov + (fov - fromFov) * w;
      }
      camera.updateProjectionMatrix();
      camera.updateMatrixWorld();
      if (phase === 'in' && t >= inLen) {
        phase = 'hold';
        fade(0);
      }

      const beats = req!.scene.beats;
      if (beat < 0) {
        if (t >= inLen + LEAD_IN) startBeat(0);
      } else if (gap > 0) {
        gap -= dt;
        if (gap <= 0) {
          if (beat + 1 < beats.length) startBeat(beat + 1);
          else return finish();
        }
      } else {
        beatT += dt;
        if (beatOver()) {
          talker = -1;
          gap = beat + 1 < beats.length ? BEAT_GAP : END_HOLD;
        }
      }
      if (t >= maxT) return finish();

      if (basket.visible) {
        // the basket starts down once the shot is up
        const kb = ease(Math.min(Math.max(t - inLen, 0) / BASKET_DROP, 1));
        const y = basketTop + (basketBottom - basketTop) * kb;
        box.position.y = y - basket.position.y;
        const knot = y + 0.14; // the box's top
        rope.scale.y = Math.max(basketTop - knot, 0.01);
        rope.position.y = (basketTop + knot) / 2 - basket.position.y;
      }
      for (let i = 0; i < cast; i++) {
        const a = actors[i];
        const want = i === talker ? 1 : 0;
        a.mix += Math.sign(want - a.mix) * Math.min(Math.abs(want - a.mix), dt / 0.3);
        a.pose.mix = a.mix;
        a.pose.tA = a.pose.tB = t + i * 0.7;
      }
      crowd.draw(poses, cast, camera.position.x, camera.position.z);
    },
  };

  // Dev console: __cs.list() names every story scene; __cs.play('teklif_arrival') plays one where the car is.
  // Door, balcony and shop-front scenes use the nearest fitting anchor (or anchorId), else the shot beside the car.
  if (import.meta.env.DEV) {
    const api = {
      list: () => Object.keys({ ...devScenes(), ...devMoments() }),
      resetMoments: devMomentsReset,
      // Where the playing scene's figures and camera stand (staging checks), and the probe itself.
      cast: () => ({ cam: shot.p.toArray(), look: shot.look.toArray(), cast: actors.slice(0, cast).map((a) => [a.role, a.pose.x, a.pose.y, a.pose.z]) }),
      probe,
      play(id: string, anchorId?: string) {
        const s = { ...devScenes(), ...devMoments() }[id];
        if (!s) return `unknown scene; __cs.list() has them`;
        const type = s.template === 'shopfront' ? 'pickup' : 'door';
        const near = s.template === 'door' || s.template === 'balcony' || s.template === 'shopfront'
          ? anchorsNear(camera.position.x, camera.position.z, 2000, type).find((a) => s.template !== 'balcony' || (a.type === 'door' && a.balcony))
          : undefined;
        const doorAnchor = anchorId ?? near?.id;
        player.play(doorAnchor ? { scene: s, doorAnchor } : { scene: s }, () => console.info('[cs] done', id));
        return doorAnchor ?? s.anchor ?? null;
      },
    };
    (window as unknown as { __cs: typeof api }).__cs = api;
  }

  return player;
}
