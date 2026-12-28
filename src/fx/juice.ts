import * as THREE from 'three';
import type { Car } from '../car';
import { activeVehicleId, partLevels } from '../game/economy';
import { activeVehicle } from '../game/vehicles';
import { pipeMouths } from '../partsModel';
import { MOBILE } from '../quality';
import { playSfx, type SampleId } from '../sfx';
import { createBits, type Bit } from './bits';
import { createSkids } from './skids';
import { createSmoke } from './smoke';

// Game-feel effects around the car: tire smoke + skid marks from wheel slip, boost flames, impact sparks and
// debris, the fake-road crash, package breaks and the delivery confetti. All pooled; phones get smaller pools.

const DEG = Math.PI / 180;
// Pat-pat exhaust: soft sprite puffs per second at idle and at redline, growing from size0 to size1 (m) while they
// fade out over `life` s. Own small sprite pool: the shared cartoon smoke reads as solid discs at this size.
const CHUG = { idleRate: 3, revRate: 9, color: 0x3e3b38, pool: 14, size0: 0.12, size1: 0.75, life: 1.3, alpha: 0.6, rise: 1.3 };
const SMOKE_MAX = MOBILE ? 140 : 380;
const BITS_MAX = MOBILE ? 140 : 360;
const SKID_SEGMENTS = MOBILE ? 500 : 1600;
const PUFF_RATE = MOBILE ? 14 : 30; // puffs/s per rear wheel at full slip
const BITS_MUL = MOBILE ? 0.6 : 1;
const SLIP_FROM = 9 * DEG;
const SLIP_FULL = 28 * DEG;
const SPARK_COLOR = new THREE.Color(3.2, 2.1, 0.7); // > 1: blooms
const FLAME_COLORS = [new THREE.Color(3, 1.3, 0.35), new THREE.Color(2.6, 2, 0.6)];
const SPARK_FLAMES = [new THREE.Color(0.4, 1.4, 3), new THREE.Color(1.2, 2.2, 3)]; // an electric motor's
// A tuned engine: flames and bangs grow per level, and gear changes under power spit one, at this chance by level.
const HEAT_PER_LEVEL = 0.35;
const SHIFT_POP = [0, 0.35, 0.6, 0.9];
const SHIFT_POP_GAP = 0.7; // s
// Exhaust pops through a drift boost: a quick double bang at the start, then one every POP_GAP s.
const POP_DOUBLE = 0.07; // s
const POP_GAP = [0.12, 0.32]; // s
const SOOT = new THREE.Color(0x4a4440);
const COIN_COLOR = new THREE.Color(2, 1.45, 0.35);
const CONFETTI = [0xd9702e, 0x2a9d8f, 0xf0b43c, 0xf4ecd9, 0xe4b9a9].map((c) => new THREE.Color(c));
const DUST = new THREE.Color(0xb9b0a2);
const DEBRIS = [0x2b2a29, 0xbfd7e0].map((c) => new THREE.Color(c));
const PLASTER = [0xd9d3c7, 0xe8dcc2, 0x8e867a].map((c) => new THREE.Color(c));
// Smoke tint climbs with the drift chain: grey → warm cream → orange → mint.
const CHAIN_SMOKE = [0xe6e2da, 0xf3dcae, 0xee8a45, 0x8fd6cd].map((c) => new THREE.Color(c));
const SPLAT_LIFE = 12; // s
const SPLAT_FADE = 3; // s

type BreakStyle = { colors: THREE.Color[]; shape: 'blob' | 'shard' | 'chunk'; splat: THREE.Color | null; extra?: THREE.Color };
const col = (...c: number[]) => c.map((x) => new THREE.Color(x));
const CREAM: BreakStyle = { colors: col(0xfff4e6, 0xf6c7d0, 0xe9b88f), shape: 'blob', splat: new THREE.Color(0xfff1e0) };
const GLASS: BreakStyle = { colors: [new THREE.Color(1.5, 1.8, 2), ...col(0xbfd7e0, 0x9fb8c4)], shape: 'shard', splat: null };
const BREAK_STYLES: Record<string, BreakStyle> = {
  cake: CREAM,
  wedding_cake: CREAM,
  baklava: { colors: col(0xe0a640, 0xc8843a, 0x6f9a4a), shape: 'blob', splat: new THREE.Color(0xe0a640) },
  eggs: { colors: col(0xfaf6ee, 0xffc93c, 0xf2e6d0), shape: 'blob', splat: new THREE.Color(0xffc93c) },
  tea_glasses: GLASS,
  phone: GLASS,
  tv: GLASS,
  vase_flowers: { ...GLASS, extra: new THREE.Color(0xe4b9a9) },
  fish: { colors: col(0x7fc8f0, 0xa8dcf5), shape: 'blob', splat: new THREE.Color(0x7fc8f0), extra: new THREE.Color(0xf08a3c) },
};
// Sound for a package break, by the same item families as the burst.
export function breakSfx(itemId: string): SampleId {
  const st = BREAK_STYLES[itemId];
  if (!st) return 'crunch_light';
  return st.shape === 'shard' ? 'glass_break' : 'cake_splat';
}

const GENERIC: BreakStyle = { colors: col(0xb98b5a, 0xf4ecd9, 0x8a5f3c), shape: 'chunk', splat: null };

const rand = (a: number, b: number) => a + Math.random() * (b - a);
const pick = <T>(list: T[]): T => list[Math.floor(Math.random() * list.length)];
const clamp01 = (x: number) => Math.min(Math.max(x, 0), 1);

// A blobby splat: a disc plus a ring of droplets, drawn once and tinted per material.
// Radial alpha falloff, no hard edge.
function softPuffTexture(): THREE.Texture {
  const c = document.createElement('canvas');
  c.width = c.height = 64;
  const g = c.getContext('2d')!;
  const grad = g.createRadialGradient(32, 32, 0, 32, 32, 32);
  grad.addColorStop(0, 'rgba(255,255,255,0.9)');
  grad.addColorStop(0.45, 'rgba(255,255,255,0.45)');
  grad.addColorStop(1, 'rgba(255,255,255,0)');
  g.fillStyle = grad;
  g.fillRect(0, 0, 64, 64);
  const tex = new THREE.CanvasTexture(c);
  tex.colorSpace = THREE.SRGBColorSpace;
  return tex;
}

function splatTexture(): THREE.Texture {
  const c = document.createElement('canvas');
  c.width = c.height = 128;
  const g = c.getContext('2d')!;
  g.fillStyle = '#fff';
  const blob = (x: number, y: number, r: number) => {
    g.beginPath();
    g.arc(x, y, r, 0, Math.PI * 2);
    g.fill();
  };
  blob(64, 64, 30);
  for (let i = 0; i < 9; i++) {
    const a = (i / 9) * Math.PI * 2 + Math.random() * 0.4;
    const d = 30 + Math.random() * 22;
    blob(64 + Math.cos(a) * d, 64 + Math.sin(a) * d, 4 + Math.random() * 9);
    blob(64 + Math.cos(a) * d * 0.7, 64 + Math.sin(a) * d * 0.7, 8 + Math.random() * 6);
  }
  const tex = new THREE.CanvasTexture(c);
  tex.colorSpace = THREE.SRGBColorSpace;
  return tex;
}

export function createJuice(scene: THREE.Scene, camera: THREE.PerspectiveCamera, renderer: THREE.WebGLRenderer, car: Car) {
  const smoke = createSmoke(scene, SMOKE_MAX);
  const bits = createBits(scene, BITS_MAX);
  const skids = createSkids(scene, SKID_SEGMENTS, car.wheelCount);
  const g = car.model.group;
  const fwd = new THREE.Vector3();
  const left = new THREE.Vector3();
  const at = new THREE.Vector3();
  const tint = new THREE.Color();
  const prevVel = new THREE.Vector3();
  const puffAcc = new Float32Array(car.wheelCount);
  let flameAcc = 0;
  let wasBoosting = false;
  let popIn = 0; // s to the next exhaust pop while boosting
  let gear = 1;
  let shiftPopIn = 0; // s until a gear change may spit again
  const mouth = new THREE.Vector3();
  let chugAcc = 0;
  let chugNext = 0;
  const chugTex = softPuffTexture();
  const chugs = Array.from({ length: CHUG.pool }, () => {
    const mat = new THREE.SpriteMaterial({ map: chugTex, color: CHUG.color, transparent: true, depthWrite: false, opacity: 0 });
    const sprite = new THREE.Sprite(mat);
    sprite.visible = false;
    sprite.renderOrder = 2;
    scene.add(sprite);
    return { sprite, mat, age: CHUG.life, vel: new THREE.Vector3() };
  });

  const splatTex = splatTexture();
  const splats = Array.from({ length: 3 }, () => {
    const mat = new THREE.MeshBasicMaterial({
      map: splatTex, transparent: true, depthWrite: false, polygonOffset: true, polygonOffsetFactor: -3, polygonOffsetUnits: -3,
    });
    const mesh = new THREE.Mesh(new THREE.PlaneGeometry(2.6, 2.6).rotateX(-Math.PI / 2), mat);
    mesh.visible = false;
    mesh.renderOrder = 1;
    scene.add(mesh);
    return { mesh, mat, age: SPLAT_LIFE };
  });
  let nextSplat = 0;

  function axes() {
    fwd.set(0, 0, 1).applyQuaternion(g.quaternion);
    left.set(1, 0, 0).applyQuaternion(g.quaternion);
  }

  function groundY(): number {
    let y = 0;
    for (let i = 0; i < car.wheelCount; i++) {
      car.wheelGround(i, at);
      y += at.y;
    }
    return y / car.wheelCount;
  }

  function puff(x: number, y: number, z: number, vx: number, vy: number, vz: number, size: number, life: number, alpha: number, color: THREE.Color) {
    smoke.emit({ x, y, z, vx, vy, vz, size0: size * 0.3, size1: size, life, alpha, color });
  }

  function dustCloud(x: number, y: number, z: number, n: number, size: number) {
    for (let i = 0; i < n; i++) {
      puff(x + rand(-0.6, 0.6), y + rand(0, 0.5), z + rand(-0.6, 0.6), rand(-2, 2), rand(0.5, 2), rand(-2, 2), size * rand(0.7, 1.2), rand(0.9, 1.5), 0.75, DUST);
    }
  }

  function emitBits(n: number, gy: number, make: (i: number) => Bit) {
    const count = Math.max(1, Math.round(n * BITS_MUL));
    for (let i = 0; i < count; i++) bits.emit(make(i), gy);
  }

  // Tire smoke + skids from each wheel's slip. chain: the drift chain multiplier (1 = none).
  function tires(dt: number, chain: number, handbrake: boolean) {
    const s = car.stats;
    const moving = clamp01((s.speed - 3) / 8);
    const level = Math.min(chain - 1, 3);
    const color = CHAIN_SMOKE[Math.max(level, 0)];
    const grow = 1 + Math.min(chain, 8) * 0.08;
    const v = car.body.linvel();
    for (let i = 0; i < car.wheelCount; i++) {
      const rear = car.isRearWheel(i);
      const grounded = car.wheelGround(i, at);
      let k = clamp01((car.wheelSlip(i) - SLIP_FROM) / (SLIP_FULL - SLIP_FROM)) * moving;
      if (rear && s.drifting) k = Math.max(k, 0.55 * moving);
      if (rear && handbrake) k = Math.max(k, 0.7 * moving);
      if (!rear) k *= 0.6;
      skids.mark(i, at.x, at.y, at.z, left.x, left.z, grounded && k > 0.15 ? 0.25 + 0.5 * k : 0);
      if (!rear || !grounded || k < 0.1) continue;
      puffAcc[i] += dt * PUFF_RATE * k * (1 + Math.max(level, 0) * 0.15);
      while (puffAcc[i] >= 1) {
        puffAcc[i] -= 1;
        const side = rand(-1, 1);
        puff(
          at.x + rand(-0.15, 0.15), at.y + 0.25, at.z + rand(-0.15, 0.15),
          v.x * 0.15 + left.x * side * 0.8, rand(0.4, 1), v.z * 0.15 + left.z * side * 0.8,
          rand(2.2, 3.2) * grow * (0.6 + 0.4 * k), rand(1, 1.6) * (MOBILE ? 0.8 : 1), 0.45 + 0.35 * k, color,
        );
      }
    }
  }

  // Half-length of the shown vehicle (model bounds × placeholder scale).
  const halfL = () => (car.model.dims.bounds.max.z - car.model.dims.bounds.min.z) * g.scale.z * 0.5;

  const engineLevel = () => partLevels(activeVehicleId()).engine;
  const heat = () => 1 + HEAT_PER_LEVEL * engineLevel();
  const flame = () => pick(activeVehicle().sound.electric ? SPARK_FLAMES : FLAME_COLORS);

  // One of the pipes' mouths in the world.
  function exhaust() {
    const [x, y, z] = pick(pipeMouths(car.model.file ?? '', engineLevel()));
    return mouth.set(x, y + car.model.body.position.y, z).multiply(g.scale).applyQuaternion(g.quaternion).add(g.position);
  }

  // Vehicles with an `fx_exhaust` empty (the pat-pat's stack) puff soot rings, faster as the engine revs.
  function chug(dt: number) {
    const stack = car.model.root?.getObjectByName('fx_exhaust');
    if (!stack) return;
    chugAcc += dt * (CHUG.idleRate + (CHUG.revRate - CHUG.idleRate) * car.stats.rpm);
    if (chugAcc < 1) return;
    chugAcc %= 1;
    const p = chugs[chugNext];
    chugNext = (chugNext + 1) % chugs.length;
    stack.getWorldPosition(p.sprite.position);
    const v = car.body.linvel();
    p.vel.set(v.x * 0.3 + rand(-0.15, 0.15), CHUG.rise * rand(0.8, 1.2), v.z * 0.3 + rand(-0.15, 0.15));
    p.age = 0;
    p.sprite.visible = true;
  }

  function updateChugs(dt: number) {
    for (const p of chugs) {
      if (!p.sprite.visible) continue;
      p.age += dt;
      if (p.age >= CHUG.life) {
        p.sprite.visible = false;
        continue;
      }
      const k = p.age / CHUG.life;
      p.vel.multiplyScalar(Math.exp(-1.5 * dt));
      p.sprite.position.addScaledVector(p.vel, dt);
      p.sprite.scale.setScalar(CHUG.size0 + (CHUG.size1 - CHUG.size0) * Math.sqrt(k));
      p.mat.opacity = CHUG.alpha * Math.min(1, k * 8) * (1 - k); // quick fade-in, long soft fade-out
    }
  }

  // One backfire: a spit of flame streaks out of the exhaust, a soot puff and the bang.
  function pop(power: number) {
    const e = exhaust();
    const h = heat();
    emitBits(Math.round(10 * power * h), groundY(), () => ({
      x: e.x, y: e.y, z: e.z,
      vx: -fwd.x * rand(4, 9) * power + rand(-1.5, 1.5), vy: rand(0.3, 2), vz: -fwd.z * rand(4, 9) * power + rand(-1.5, 1.5),
      sx: 0.09 * h, sy: 0.09 * h, sz: 0.45 * h, life: rand(0.15, 0.3), color: flame(), streak: true, gravity: 2, drag: 4,
    }));
    puff(e.x, e.y, e.z, -fwd.x * 1.5, 0.8, -fwd.z * 1.5, 0.9 + 0.5 * power, 0.6, 0.45, SOOT);
    playSfx('pop', Math.min(1, 0.45 + 0.35 * power) * (0.8 + 0.2 * h));
  }

  // Upshifts of a tuned engine spit a flame.
  function shiftFx(dt: number) {
    const up = car.stats.gear > gear;
    gear = car.stats.gear;
    shiftPopIn -= dt;
    if (!up || shiftPopIn > 0 || Math.random() >= SHIFT_POP[engineLevel()]) return;
    shiftPopIn = SHIFT_POP_GAP;
    pop(rand(0.4, 0.7));
  }

  function boostFx(dt: number) {
    const boosting = car.stats.boosting;
    if (boosting && !wasBoosting) {
      const e = exhaust();
      const gy = groundY();
      const h = heat();
      emitBits(22 * h, gy, () => ({
        x: e.x, y: e.y, z: e.z,
        vx: -fwd.x * rand(5, 11) + rand(-2.5, 2.5), vy: rand(0.5, 3.5), vz: -fwd.z * rand(5, 11) + rand(-2.5, 2.5),
        sx: 0.08 * h, sy: 0.08 * h, sz: 0.55 * h, life: rand(0.25, 0.5), color: flame(), streak: true, gravity: 4, drag: 3,
      }));
      for (let i = 0; i < 6; i++) {
        const a = (i / 6) * Math.PI * 2;
        puff(e.x, e.y, e.z, Math.cos(a) * 2.5 - fwd.x * 2, Math.sin(a) * 1.2 + 0.6, Math.sin(a) * 2.5 - fwd.z * 2, 1.8, 0.7, 0.6, CHAIN_SMOKE[1]);
      }
      playSfx('pop', 1);
      popIn = POP_DOUBLE;
    }
    wasBoosting = boosting;
    if (!boosting) return;
    popIn -= dt;
    if (popIn <= 0) {
      pop(rand(0.6, 1.4));
      popIn = rand(POP_GAP[0], POP_GAP[1]);
    }
    flameAcc += dt * (MOBILE ? 25 : 45);
    const gy = flameAcc >= 1 ? groundY() : 0;
    const h = heat();
    while (flameAcc >= 1) {
      flameAcc -= 1;
      const e = exhaust();
      bits.emit({
        x: e.x, y: e.y, z: e.z,
        vx: -fwd.x * rand(3, 6) + rand(-0.5, 0.5), vy: rand(0, 0.8), vz: -fwd.z * rand(3, 6) + rand(-0.5, 0.5),
        sx: 0.12 * h, sy: 0.12 * h, sz: 0.35 * h, life: rand(0.12, 0.22), color: flame(), streak: true, gravity: -1, drag: 4,
      }, gy);
    }
  }

  function updateSplats(dt: number) {
    for (const s of splats) {
      if (!s.mesh.visible) continue;
      s.age += dt;
      s.mat.opacity = 0.92 * clamp01((SPLAT_LIFE - s.age) / SPLAT_FADE);
      if (s.age >= SPLAT_LIFE) s.mesh.visible = false;
    }
  }

  return {
    // dt 0 during hit-stop: everything holds still.
    update(dt: number, chain: number, handbrake: boolean, simulate: boolean) {
      axes();
      if (simulate && dt > 0) {
        tires(dt, chain, handbrake);
        shiftFx(dt);
        boostFx(dt);
        chug(dt);
      }
      if (dt > 0) {
        smoke.update(dt, camera, renderer);
        updateChugs(dt);
        bits.update(dt);
        updateSplats(dt);
      }
      const v = car.body.linvel();
      prevVel.set(v.x, 0, v.z);
    },

    // A hit of `impact` m/s: sparks where the car was heading, debris and dust on hard ones.
    impact(impact: number) {
      axes();
      const dir = prevVel.lengthSq() > 1 ? prevVel.clone().normalize() : fwd.clone();
      const gy = groundY();
      const hit = at.copy(g.position).addScaledVector(dir, halfL()).setY(gy + 0.5);
      const { x, y, z } = hit;
      emitBits(Math.min(6 + impact * 1.5, 36), gy, () => ({
        x, y, z,
        vx: -dir.x * rand(1, 5) + rand(-4, 4), vy: rand(2, 6), vz: -dir.z * rand(1, 5) + rand(-4, 4),
        sx: 0.05, sy: 0.05, sz: 0.55, life: rand(0.3, 0.6), color: SPARK_COLOR, streak: true, gravity: 18, drag: 1, bounce: 0.4,
      }));
      if (impact < 9) return;
      emitBits(Math.min(impact * 0.6, 14), gy, () => {
        const sz = rand(0.07, 0.2);
        return {
          x, y, z, vx: -dir.x * rand(1, 4) + rand(-3, 3), vy: rand(3, 6), vz: -dir.z * rand(1, 4) + rand(-3, 3),
          sx: sz, sy: sz * 0.5, sz: sz * 1.3, life: rand(1.6, 2.4), color: Math.random() < 0.5 ? car.model.paint.color : pick(DEBRIS),
          spin: 12,
        };
      });
      dustCloud(x, gy, z, MOBILE ? 3 : 5, 2.4);
    },

    // The fake road turned out to be a wall: a big crunch of plaster and dust on top of the impact sparks.
    fakeHit() {
      axes();
      const dir = prevVel.lengthSq() > 1 ? prevVel.clone().normalize() : fwd.clone();
      const gy = groundY();
      const { x, z } = at.copy(g.position).addScaledVector(dir, halfL() + 0.3);
      emitBits(22, gy, () => {
        const s = rand(0.1, 0.32);
        return {
          x: x + rand(-0.8, 0.8), y: gy + rand(0.3, 1.8), z: z + rand(-0.8, 0.8),
          vx: -dir.x * rand(2, 6) + rand(-3, 3), vy: rand(2, 7), vz: -dir.z * rand(2, 6) + rand(-3, 3),
          sx: s, sy: s * 0.7, sz: s, life: rand(1.8, 2.8), color: pick(PLASTER), spin: 9, bounce: 0.25,
        };
      });
      dustCloud(x, gy, z, MOBILE ? 5 : 9, 3.4);
    },

    // The package inside just broke: a burst out of the car matching what it was, plus a splat on the road.
    packageBreak(itemId: string) {
      axes();
      const st = BREAK_STYLES[itemId] ?? GENERIC;
      const gy = groundY();
      const x = g.position.x, y = g.position.y + 1.5, z = g.position.z;
      const v = car.body.linvel();
      emitBits(26, gy, () => {
        const s = st.shape === 'shard' ? rand(0.08, 0.18) : rand(0.1, 0.26);
        return {
          x: x + rand(-0.4, 0.4), y, z: z + rand(-0.4, 0.4),
          vx: v.x * 0.5 + rand(-4, 4), vy: rand(3, 8), vz: v.z * 0.5 + rand(-4, 4),
          sx: s, sy: st.shape === 'shard' ? 0.02 : s * 0.7, sz: st.shape === 'shard' ? s * 0.6 : s,
          life: rand(1.8, 3), color: pick(st.colors), spin: st.shape === 'blob' ? 4 : 14,
          bounce: st.shape === 'blob' ? 0 : 0.45,
        };
      });
      if (st.extra) {
        bits.emit({
          x, y: y + 0.3, z, vx: rand(-2, 2), vy: 8, vz: rand(-2, 2), sx: 0.3, sy: 0.12, sz: 0.16,
          life: 3, color: st.extra, spin: 15, bounce: 0.7,
        }, gy);
      }
      if (st.shape !== 'blob') dustCloud(x, gy, z, 3, 2);
      if (st.splat) {
        const s = splats[nextSplat];
        nextSplat = (nextSplat + 1) % splats.length;
        s.mesh.position.set(x, gy + 0.03, z);
        s.mesh.rotation.y = Math.random() * Math.PI * 2;
        s.mat.color.copy(tint.copy(st.splat));
        s.age = 0;
        s.mesh.visible = true;
      }
    },

    // Drop-off: a fountain of coins (more stars, more coins) and confetti.
    delivered(stars: number) {
      const gy = groundY();
      const x = g.position.x, y = g.position.y + 1.4, z = g.position.z;
      emitBits(4 + stars * 3, gy, () => ({
        x, y, z, vx: rand(-2.5, 2.5), vy: rand(5, 8), vz: rand(-2.5, 2.5),
        sx: 0.24, sy: 0.05, sz: 0.24, life: rand(1.8, 2.4), color: COIN_COLOR, spin: 12, bounce: 0.45,
      }));
      emitBits(30, gy, () => ({
        x, y, z, vx: rand(-3, 3), vy: rand(6, 9), vz: rand(-3, 3),
        sx: 0.15, sy: 0.012, sz: 0.1, life: rand(2.5, 3.2), color: pick(CONFETTI), gravity: 4, drag: 2.2, spin: 9, bounce: 0,
      }));
    },

    // Late, ruined or cancelled: one deadpan grey poof.
    failed() {
      dustCloud(g.position.x, groundY(), g.position.z, 4, 2.6);
    },

    clear() {
      smoke.clear();
      bits.clear();
      skids.clear();
      for (const s of splats) s.mesh.visible = false;
      for (const p of chugs) p.sprite.visible = false;
    },
  };
}
