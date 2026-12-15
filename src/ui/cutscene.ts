import * as THREE from 'three';
import './cutscene.css';
import { createPedCrowd, pickLook, type PedPose } from '../world/pedRig';
import type { Archetype } from '../world/pedCast';
import { anchorById } from '../world/tiles/anchors';
import type { Vec3 } from '../world/tiles/anchorTypes';
import type { CutsceneRequest } from '../game/missions/contract';
import type { L10n, Voice } from '../game/types';
import { tx } from '../game/lang';
import { asArchetype, speakerFor } from '../fx/doorFigure';

// Code-driven cutscenes (S6, reused by the S8 FTUE): letterbox, a held shot from the anchor's camera mark, street-cast
// figures on the character marks and the beats spoken one after another. Skippable; the shift's clocks wait for onDone.

const BLEND = 0.4; // s, chase cam → shot and back
const MAX_SECONDS = 6;
const READ_RATE = 14; // chars/s: a beat whose line never reports its end lasts this long (+ BEAT_PAD)
const BEAT_PAD = 1.2; // s
const BEAT_GAP = 0.25; // s between beats
const UNSTARTED = 3; // s: a line still queued after this runs on the clock alone
const SKIP_GRACE = 0.3; // s: the key that triggered the scene must not skip it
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

export function createCutscenePlayer(scene: THREE.Scene, camera: THREE.PerspectiveCamera, voice: Voice, root: HTMLElement): CutscenePlayer {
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
  root.append(bars);

  let phase: Phase = 'idle';
  let req: CutsceneRequest | null = null;
  let done: (() => void) | null = null;
  let t = 0; // s since play (in, hold) or since the blend back started (out)
  let maxT = MAX_SECONDS;
  let carShot: 'incar' | 'near' | null = null; // shots that follow the car instead of a fixed mark
  const shot: Shot = { p: new THREE.Vector3(), look: new THREE.Vector3(), fov: 50 };
  const shotQ = new THREE.Quaternion();
  const fromP = new THREE.Vector3();
  const fromQ = new THREE.Quaternion();
  let fromFov = 50;
  const m4 = new THREE.Matrix4();
  const fwd = new THREE.Vector3();

  let beat = -1;
  let beatT = 0;
  let beatStarted = false;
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
  function setCarShot(car: THREE.Object3D) {
    const c = carFrame(car);
    const rx = -c.fz, rz = c.fx;
    if (carShot === 'incar') {
      shot.p.set(c.x + rx * 0.5 - c.fx * 3.4, c.y + 1.9, c.z + rz * 0.5 - c.fz * 3.4);
      shot.look.set(c.x + c.fx * 10, c.y + 1.2, c.z + c.fz * 10);
      shot.fov = 55;
    } else {
      shot.p.set(c.x + rx * 5 + c.fx * 3, c.y + 2, c.z + rz * 5 + c.fz * 3);
      shot.look.set(c.x + rx * 1.5, c.y + 1, c.z + rz * 1.5);
      shot.fov = 45;
    }
  }

  function stage(car: THREE.Object3D) {
    const s = req!.scene;
    cast = 0;
    carShot = null;
    basket.visible = false;
    const id = req!.doorAnchor ?? s.anchor;
    const a = s.template === 'incar' || !id ? undefined : anchorById(id);
    if (s.template === 'incar') {
      carShot = 'incar';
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
    // No anchor: a shot beside the car, the cast on the sidewalk next to it.
    carShot = 'near';
    const c = carFrame(car);
    roles().forEach((role, i) => {
      const x = c.x - c.fz * 2.5 + c.fx * (1 - i * SIDE_STEP), z = c.z + c.fx * 2.5 + c.fz * (1 - i * SIDE_STEP);
      addActor(role, x, c.y - 0.4, z, Math.atan2(c.x - x, c.z - z));
    });
  }

  function startBeat(i: number) {
    beat = i;
    beatT = 0;
    beatStarted = beatSeen = false;
    const b = req!.scene.beats[i];
    const named = b.role ? actors.slice(0, cast).findIndex((a) => a.role === b.role) : -1;
    talker = b.speaker === 'yoldas' ? -1 : named >= 0 ? named : actors.slice(0, cast).findIndex((a) => a.role !== 'courier');
    voice.sayText(b.line, { speaker: speakerFor(b.speaker, b.label), critical: true, onPlay: () => (beatStarted = true) });
  }

  // The beat's line has finished (or would have, read at READ_RATE).
  function beatOver(): boolean {
    const b = req!.scene.beats[beat];
    const text = tx(b.line);
    if (beatT > text.length / READ_RATE + BEAT_PAD + (beatStarted ? 0 : UNSTARTED)) return true;
    if (!beatStarted) return false;
    const cur = voice.current();
    if (cur) beatSeen = true;
    return beatSeen && !cur;
  }

  function finish(cut: boolean) {
    if (cut) voice.flush();
    phase = 'out';
    t = 0;
    fromP.copy(camera.position);
    fromQ.copy(camera.quaternion);
    fromFov = camera.fov;
    cast = 0;
    crowd.draw(poses, 0);
    basket.visible = false;
    bars.classList.remove('on');
    const cb = done;
    done = null;
    req = null;
    cb?.();
  }

  function skip() {
    if ((phase === 'in' || phase === 'hold') && t > SKIP_GRACE) finish(true);
  }
  addEventListener('keydown', (e) => {
    if (!e.repeat && (e.code === 'Space' || e.code === 'Enter')) skip();
  });
  bars.addEventListener('pointerdown', skip);

  const ease = (x: number) => x * x * (3 - 2 * x);

  return {
    play(r, onDone) {
      if (phase === 'in' || phase === 'hold') finish(true);
      req = r;
      done = onDone;
      maxT = r.scene.maxSeconds ?? MAX_SECONDS;
      fromP.copy(camera.position);
      fromQ.copy(camera.quaternion);
      fromFov = camera.fov;
      phase = 'in';
      t = 0;
      gap = 0;
      beat = -1;
      talker = -1;
      voice.flush();
      hint.textContent = tx(SKIP);
      bars.classList.add('on');
      pendingStage = true;
    },
    ownsCamera: () => phase === 'in' || phase === 'hold',
    active: () => phase === 'in' || phase === 'hold',
    update(dt, car) {
      if (phase === 'idle') return;
      t += dt;
      if (phase === 'out') {
        // the chase camera has written this frame's pose: ease from the held shot back to it
        const w = ease(Math.min(t / BLEND, 1));
        camera.position.lerpVectors(fromP, camera.position, w);
        camera.quaternion.slerpQuaternions(fromQ, camera.quaternion, w);
        camera.fov = fromFov + (camera.fov - fromFov) * w;
        camera.updateProjectionMatrix();
        camera.updateMatrixWorld();
        if (t >= BLEND) phase = 'idle';
        return;
      }
      if (pendingStage) {
        pendingStage = false;
        stage(car);
      }
      if (carShot) setCarShot(car);
      m4.lookAt(shot.p, shot.look, UP);
      shotQ.setFromRotationMatrix(m4);
      const w = phase === 'in' ? ease(Math.min(t / BLEND, 1)) : 1;
      camera.position.lerpVectors(fromP, shot.p, w);
      camera.quaternion.slerpQuaternions(fromQ, shotQ, w);
      camera.fov = fromFov + (shot.fov - fromFov) * w;
      camera.updateProjectionMatrix();
      camera.updateMatrixWorld();
      if (phase === 'in' && t >= BLEND) phase = 'hold';

      const beats = req!.scene.beats;
      if (beat < 0) startBeat(0);
      else if (gap > 0) {
        gap -= dt;
        if (gap <= 0) {
          if (beat + 1 < beats.length) startBeat(beat + 1);
          else return finish(false);
        }
      } else {
        beatT += dt;
        if (beatOver()) {
          talker = -1;
          gap = BEAT_GAP;
        }
      }
      if (t >= maxT) return finish(true);

      if (basket.visible) {
        const k = ease(Math.min(t / BASKET_DROP, 1));
        const y = basketTop + (basketBottom - basketTop) * k;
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
}
