import * as THREE from 'three';
import './cutscene.css';
import { createPedCrowd, pickLook, type PedPose } from '../world/pedRig';
import type { Archetype } from '../world/pedCast';
import { anchorById, anchorsNear } from '../world/tiles/anchors';
import type { Vec3 } from '../world/tiles/anchorTypes';
import type { CutsceneBeat, CutsceneRequest } from '../game/missions/contract';
import { devScenes } from '../game/missions/stories';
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
const UNSTARTED = 3; // s: a beat the voice never started runs on the clock alone after this
const SKIP_GRACE = 0.6; // s: the key or tap that triggered the scene (or a thumb on the gas) must not skip it
// A slow push-in over the held shot, so a 10 s line is not a still frame.
const PUSH = 0.7; // m toward the look point
const PUSH_FOV = 0.06; // share of the fov narrowed
const PUSH_TIME = 10; // s
const STOP_DECEL = 6; // m/s²: braking estimate for where the car comes to rest (shot beside the car); low = short of it
const STOP_MAX = 25; // m
const MAX_CAST = 4;
const BASKET_DROP = 2.5; // s from the balcony rail to the sidewalk
const SIDE_STEP = 1; // m between figures that share a door
const ROLE_ARCH: Record<string, Archetype> = {
  customer: 'kadin', kapici: 'amca', fishmonger: 'amca', courier: 'genc_m', neighbour: 'teyze', friend: 'genc_m', passenger: 'genc_f',
};
const SKIP: L10n = { en: 'Skip ›', tr: 'Geç ›' };
const UP = new THREE.Vector3(0, 1, 0);

type Shot = { p: THREE.Vector3; look: THREE.Vector3; fov: number };
type Actor = { role: string; pose: PedPose; mix: number };
type Phase = 'idle' | 'in' | 'hold' | 'out';

export interface CutscenePlayer {
  play(req: CutsceneRequest, onDone: () => void): void;
  ownsCamera(): boolean; // blend-in and the shot: the chase camera stays off
  active(): boolean; // driving input is suspended (until the blend back starts)
  update(dt: number, car: THREE.Object3D): void; // after the chase camera
}

export function createCutscenePlayer(
  scene: THREE.Scene, camera: THREE.PerspectiveCamera, voice: Voice & VoiceHold, root: HTMLElement,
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
    const out = new Set<string>([...Object.keys(s.cast ?? {}), ...s.beats.flatMap((b) => (b.role ? [b.role] : []))]);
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

  function stage(car: THREE.Object3D) {
    const s = req!.scene;
    cast = 0;
    incar = false;
    basket.visible = false;
    const id = req!.doorAnchor ?? s.anchor;
    const a = s.template === 'incar' || !id ? undefined : anchorById(id);
    if (s.template === 'incar') {
      incar = true;
      setCarShot(car);
      return;
    }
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
        basketTop = b.basket[1] + b.height;
        basketBottom = b.basket[1] + 0.14;
        basket.position.set(b.basket[0], basketTop, b.basket[2]);
        basket.visible = true;
        shot.look.set(b.basket[0], b.basket[1] + b.height * 0.55, b.basket[2]);
        shot.fov = a.cam.fov + 6;
        const back = 0.6; // towards the facade
        addActor(list[0], b.basket[0] + Math.sin(a.heading) * back, basketTop - 1.1, b.basket[2] + Math.cos(a.heading) * back, out);
        list.shift();
      }
      list.forEach((role, i) => {
        if (role === 'kapici' && a.type === 'door' && a.kapici) {
          addActor(role, a.kapici.p[0], a.kapici.p[1], a.kapici.p[2], a.kapici.heading);
          return;
        }
        // side by side along the facade
        const off = i * SIDE_STEP;
        addActor(role, dx - Math.cos(a.heading) * off, dy, dz + Math.sin(a.heading) * off, out);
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

  function startBeat(i: number) {
    beat = i;
    beatT = 0;
    beatSeen = false;
    const b = req!.scene.beats[i];
    const named = b.role ? actors.slice(0, cast).findIndex((a) => a.role === b.role) : -1;
    talker = b.speaker === 'yoldas' ? -1 : named >= 0 ? named : actors.slice(0, cast).findIndex((a) => a.role !== 'courier');
    voice.sayBeat(b.line, { speaker: speakerFor(b.speaker, b.label) });
  }

  // The beat's line has been said (its subtitle may linger; the next beat replaces it).
  function beatOver(): boolean {
    if (voice.speaking()) {
      beatSeen = true;
      return false;
    }
    if (beatSeen) return true;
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
      list: () => Object.keys(devScenes()),
      play(id: string, anchorId?: string) {
        const s = devScenes()[id];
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
